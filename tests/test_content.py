"""Regression checks for the finished plugin, music and compatibility meshes."""
from array import array
import hashlib
import json
import re
import struct
import sys
import tempfile
import unittest
import wave
from pathlib import Path
from fo4tools import ba2, esprefs, esptree, espwrite as W, nif

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from verify_archive import verify as verify_archive, RESOURCES, ARCHIVE_RESOURCES
from verify_decal_meshes import verify as verify_decal_mesh

IGNORED = {0x020008B1: {'MOD2', 'KWDA', 'KSIZ', 'APPR'}, 0x02000800: {'MOD2', 'MOD3'}}
GUITAR_PROSE = (b'Found a guitar in a house the raiders had been using. Left behind. Still had all six strings.\n\n'
                b'Brought it back. Played a little after dark. Put some on a spare tape.\n\n')


def fingerprint(r):
    # Remove only the explicitly approved insertion, not the other diary pages.
    subs = [(s.sig, s.payload.replace(GUITAR_PROSE, b'') if r.fid == 0x02000950 and s.sig == 'UNAM'
             else s.payload) for s in r.subs if s.sig not in IGNORED.get(r.fid, set())]
    value = [r.sig, r.fid, r.flags, r.form_version, r.vc, r.unknown,
             [(sig, payload.hex()) for sig, payload in subs]]
    return hashlib.sha256(json.dumps(value, separators=(',', ':')).encode()).hexdigest()


class ContentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tree = esptree.load(ROOT / 'Data/fallchildrens_ncr_armor_redux.esp')
        # Compare the old compatibility fixture in its original file namespace.
        # New upstream overrides are tested separately, never mistaken for ours.
        def own(items):
            result = []
            for item in items:
                if isinstance(item, W.Group):
                    item.items = own(item.items)
                    if item.items: result.append(item)
                elif item.fid >> 24 not in (2, 3): result.append(item)
            return result
        cls.tree.items = own(cls.tree.items)
        esprefs.remap_formids(cls.tree, {4: 2})
        subs = []; skip = False
        for sub in cls.tree.header.subs:
            if sub.sig == 'MAST' and sub.as_str() in ('ReduxRanger.esp', 'NVRH Enhanced.esp'):
                skip = True; continue
            if skip:
                assert sub.sig == 'DATA'; skip = False; continue
            subs.append(sub)
        cls.tree.header.subs = subs
        cls.records = {r.fid: r for r in cls.tree.walk()}
        cls.baseline = json.loads((ROOT / 'tests/fixtures/base-plugin-records.json').read_text())

    def test_existing_plugin_records_and_master_list_preserved(self):
        self.assertEqual(self.tree.masters(), self.baseline['masters'])
        self.assertEqual([(s.sig, s.payload.hex()) for s in self.tree.header.subs if s.sig != 'HEDR'],
                         [tuple(x) for x in self.baseline['protectedHeader']])
        for fid, expected in self.baseline['records'].items():
            self.assertEqual(fingerprint(self.records[int(fid, 16)]), expected, fid)
        added = set(self.records) - {int(fid, 16) for fid in self.baseline['records']}
        self.assertEqual(added, set(range(0x02000844, 0x0200086D)) | {0x02000C80, 0x02000C81, 0x02000C82, 0x02000C83, 0x02000C84})
        self.assertTrue(self.tree.header.flags & 0x200)
        self.assertTrue(all((fid & 0xFFFFFF) <= 0xFFF for fid in self.records if fid >> 24 == 2))

    def test_decal_attachment_and_all_thirteen_options(self):
        helmet = {s.sig: s.payload for s in self.records[0x020008B1].subs}
        self.assertIn(struct.pack('<I', 0x02000845), helmet['KWDA'])
        self.assertIn(struct.pack('<I', 0x02000844), helmet['APPR'])
        self.assertEqual(struct.unpack('<I', helmet['KSIZ'])[0], len(helmet['KWDA']) // 4)
        for i in range(13):
            mod = {s.sig: s.payload for s in self.records[0x02000853 + i].subs}
            recipe = {s.sig: s.payload for s in self.records[0x02000860 + i].subs}
            self.assertEqual(struct.unpack_from('<I', mod['DATA'], 16)[0], 0x02000844)
            self.assertEqual(struct.unpack_from('<I', mod['DATA'], 40)[0], 0x02000846 + i)
            self.assertEqual(struct.unpack('<I', mod['MNAM'])[0], 0x02000845)
            self.assertEqual(struct.unpack('<I', recipe['CNAM'])[0], 0x02000853 + i)

    def test_compatibility_mesh_structure_and_hidden_default(self):
        for suffix in ('', 'F', 'GO'):
            path = ROOT / f'Data/Meshes/fcNCR/ReduxHelmetDecals{suffix}.nif'
            self.assertEqual(verify_decal_mesh(path), 3)
            mesh = nif.Nif(path)
            try:
                self.assertEqual(len(mesh.blocks), 13 if suffix == 'GO' else 28)
                self.assertTrue(mesh.strs[-1].lower().endswith('decalhelmetoff.bgsm'))
                first = 10 if suffix == 'GO' else 23
                av, *_ = mesh.parse_av(0)
                root = mesh.block_data(0)
                children = struct.unpack_from('<I', root, av)[0]
                self.assertIn(first, struct.unpack_from(f'<{children}I', root, av + 4))
                if suffix != 'GO':
                    self.assertEqual(struct.unpack('<5I', mesh.block_data(24)), (0, 25, 1, 12, 0))
                    self.assertEqual(mesh.block_data(25)[20:], mesh.block_data(20)[20:])
            finally:
                mesh.f.close()

    def test_music_scene_uses_native_holotape_output(self):
        note = {s.sig: s.payload for s in self.records[0x02000C80].subs}
        sound = {s.sig: s.payload for s in self.records[0x02000C82].subs}
        self.assertEqual(note['FULL'], b"A Courier's Recording\0")
        self.assertEqual(note['DNAM'], b'\1')
        self.assertEqual(note['SNAM'], struct.pack('<I', 0x02000C81))
        scene = self.records[0x02000C81]
        fields = {s.sig: s.payload for s in scene.subs}
        self.assertEqual(fields['PNAM'], struct.pack('<I', 0x544F3))
        self.assertEqual(fields['HTID'], struct.pack('<I', 0x02000C82))
        self.assertEqual(fields['DATA'], bytes(4))
        self.assertEqual(fields['DMAX'], struct.pack('<I', 0x02000C84))
        self.assertEqual(sound['ONAM'], struct.pack('<I', 0x02000C84))
        self.assertEqual(sound['ANAM'], b'Data\\Sound\\FX\\fcNCR\\courier-recording.wav\0')
        group = self.tree.top_group('QUST')
        children = [g for g in group.items if hasattr(g, 'group_type') and g.group_type == 10
                    and g.label == struct.pack('<I', 0x544F3)]
        self.assertEqual(len(children), 1)
        self.assertIn(scene, children[0].items)

    def test_recording_level_has_no_inherited_bugle_attenuation(self):
        sound = self.records[0x02000C82]
        self.assertEqual(sound.get_payload('BNAM'), bytes.fromhex('000080000000'))
        self.assertEqual(sound.get_payload('GNAM'), struct.pack('<I', 0x21B16))

    def test_recording_output_keeps_native_effect_without_extra_attenuation(self):
        output = self.records[0x02000C84]
        self.assertEqual(output.sig, 'SOPM')
        self.assertEqual(output.edid, 'fc_output_recording')
        self.assertEqual(output.get_payload('VNAM'), struct.pack('<h', 0))
        self.assertEqual(output.get_payload('ENAM'), struct.pack('<I', 0x72F3D))
        self.assertEqual(output.get_payload('NAM1'), bytes(4))
        self.assertEqual(output.get_payload('ONAM'), bytes.fromhex('4b4b4b0032323232640000004b004b0000640000004b004b'))

    def test_natick_guitar_insertion_matches_source_without_other_diary_edits(self):
        pages = [s.payload for s in self.records[0x02000950].subs if s.sig == 'UNAM' and GUITAR_PROSE in s.payload]
        self.assertEqual(len(pages), 1)
        self.assertTrue(pages[0].startswith(b'Snow since morning.'))
        self.assertIn(GUITAR_PROSE + b"Job letter's in the pack.", pages[0])
        source = (ROOT / 'diary/TAPE.md').read_text().split('December 9th\n\n')[1].split('December 18th')[0]
        self.assertIn(GUITAR_PROSE.decode().strip().replace('\n\n', '\n'), source)

    def test_music_suppression_is_private_and_scene_scoped(self):
        scene = self.records[0x02000C81]
        name = b'fcNCR_RecordingScene'
        self.assertEqual(scene.get_payload('VMAD'), struct.pack('<4H', 6, 2, 1, len(name)) + name + bytes(3))
        music = self.records[0x02000C83]
        self.assertEqual(music.sig, 'MUSC')
        self.assertEqual(music.edid, 'fc_music_recording_blocker')
        self.assertEqual(music.get_payload('FNAM'), struct.pack('<I', 0x20))
        self.assertEqual(music.get_payload('PNAM'), struct.pack('<HH', 4, 10000))
        self.assertAlmostEqual(struct.unpack('<f', music.get_payload('WNAM'))[0], 0.3)
        self.assertEqual(music.get_payload('TNAM'), struct.pack('<I', 0x137FA))
        source = (ROOT / 'scripts/fcNCR_RecordingScene.psl').read_text()
        self.assertIn('0x00000C83 "fallchildrens_ncr_armor_redux.esp"', source)
        self.assertIn('(defevent OnBegin []\n    (startup))', source)
        self.assertIn('(defevent OnEnd []\n    (release_music))', source)
        self.assertIn('(CancelTimer 1)', source)
        self.assertIn('(.Remove music)', source)
        self.assertIn('(if (IsPlaying)\n        (StartTimer 0.5 1)\n        (release_music))', source)
        self.assertIn(':event OnPlayerLoadGame\n    [sender]\n    (startup)', source)
        self.assertNotRegex(source, r'SetVolume|SetINIFloat|0x0*498[Dd]6|NativeOverlays\.')

    def test_music_is_full_length_mono_pcm_and_content_hashes_match(self):
        with wave.open(str(ROOT / 'Data/Sound/FX/fcNCR/courier-recording.wav')) as music:
            self.assertEqual((music.getnchannels(), music.getsampwidth(), music.getframerate()), (1, 2, 44100))
            self.assertAlmostEqual(music.getnframes() / music.getframerate(), 162.136667, places=4)
            samples = array('h', music.readframes(music.getnframes()))
            if sys.byteorder != 'little': samples.byteswap()
            self.assertLess(max(abs(n) for n in samples) / 32768, 0.81)
            self.assertGreater(sum(n * n for n in samples) / len(samples) / 32768**2, 0.01)
        manifest = json.loads((ROOT / 'config/content-assets.json').read_text())
        self.assertEqual(set(manifest['files']), set(RESOURCES))
        for name, expected in manifest['files'].items():
            raw = (ROOT / 'Data' / name).read_bytes()
            self.assertEqual(len(raw), expected['bytes'])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), expected['sha256'])

    def test_recording_placement_is_optional_and_persistent(self):
        source = (ROOT / 'scripts/fcNCR_HandMeDown.psl').read_text()
        start = source.index('  (defn place_natick_recording ')
        end = source.index('  (defn stock_natick ', start)
        placement = source[start:end]
        self.assertIn('(unless natick_recording_placed', placement)
        self.assertIn('(.Is3DLoaded table)', placement)
        self.assertIn('(set! natick_recording_placed true)', placement)
        self.assertNotRegex(placement, r'\((SetStage|RewardPlayerXP|PlaySound|RemoveItem)\b')
        self.assertIn('(place_natick_recording table)', source[end:])

    def test_exact_ba2_positive_and_changed_payload_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / 'script.pex'
            script.write_bytes(b'compiled PEX fixture')
            archive = Path(tmp) / 'main.ba2'
            files = [('Scripts/fcNCR_HandMeDown.pex', script.read_bytes()),
                     ('Scripts/fcNCR_RecordingScene.pex', script.read_bytes())]
            files += [(name, (ROOT / 'Data' / name).read_bytes()) for name in ARCHIVE_RESOURCES]
            ba2.write_ba2(archive, files)
            verify_archive(archive, script, script)
            ba2.write_ba2(archive, files[:-1] + [(files[-1][0], b'changed music')])
            with self.assertRaises(ValueError): verify_archive(archive, script, script)

    def test_documentation_links_and_release_facing_readme(self):
        for path in [ROOT / 'README.md', *sorted((ROOT / 'docs').glob('*.md'))]:
            for target in re.findall(r'\]\(([^)]+)\)', path.read_text()):
                if '://' not in target:
                    self.assertTrue((path.parent / target.split('#')[0]).exists(), (path, target))
        self.assertNotIn('Personal merge', (ROOT / 'README.md').read_text())
        self.assertFalse((ROOT / 'TODO.md').exists())


if __name__ == '__main__':
    unittest.main()
