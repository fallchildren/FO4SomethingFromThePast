"""Consumer integration checks: missing-DLL guard and loose artwork boundary."""
import hashlib
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from verify_overlays import verify, MANIFEST
from verify_archive import verify as verify_archive
from fo4tools import ba2


class NativeOverlaysTests(unittest.TestCase):
    def test_all_direct_framework_callers_are_guarded(self):
        source = (ROOT / 'scripts/fcNCR_HandMeDown.psl').read_text()
        functions = re.split(r'(?=^  \(defn )', source, flags=re.M)
        callers = 0
        for function in functions:
            first = re.search(r'\(NativeOverlays\.\w+', function)
            if first:
                callers += 1
                self.assertIn('(when (overlay_framework_available)', function[:first.start()])
        self.assertEqual(callers, 6)
        guard = next(f for f in functions if f.startswith('  (defn overlay_framework_available '))
        self.assertIn('(F4SE.GetPluginVersion "NativeOverlays")', guard)
        self.assertIn('(>= version 16777216)', guard)
        self.assertIn('(< version 33554432)', guard)
        self.assertNotIn('(NativeOverlays.', guard)
        for version, accepted in [(-1, False), (0, False), (131072, False), (16777215, False),
                                  (16777216, True), (33554431, True), (33554432, False)]:
            self.assertEqual(16777216 <= version < 33554432, accepted)

    def test_only_public_api_is_used(self):
        source = (ROOT / 'scripts/fcNCR_HandMeDown.psl').read_text()
        api = (ROOT / 'third_party/native-overlays/scripts/Source/NativeOverlays.psc').read_text()
        exported = set(re.findall(r'\bFunction\s+(\w+)\s*\(', api, re.I))
        self.assertEqual(len(exported), 28)
        self.assertLessEqual(set(re.findall(r'\(NativeOverlays\.(\w+)', source)), exported)

    def test_current_approved_loose_payload(self):
        manifest = verify(ROOT / 'Data')
        self.assertEqual(len(manifest['files']), 12)
        self.assertEqual(len(manifest['frameworkResources']), 2)
        # HQ maps remain framework-owned at the canonical shared paths, never NCR assets.
        self.assertEqual(set(manifest['frameworkResources']), {
            'NativeOverlays/glass-fx/toadstorm-droplets.dds',
            'NativeOverlays/glass-fx/toadstorm-rivulets.dds',
        })
        for name, resource in manifest['frameworkResources'].items():
            self.assertEqual(resource['bytes'], 22369748)
            self.assertFalse((ROOT / 'Data' / name).exists())
            data = (ROOT / 'third_party/native-overlays/Data' / name).read_bytes()
            self.assertEqual(data[84:88], b'\x00\x00\x00\x00')

    def test_visual_tuning_changes_only_requested_controls(self):
        old = json.loads((ROOT / 'tests/fixtures/overlay-1.1.0.json').read_text())
        expected = json.loads(json.dumps(old))
        expected['interiorLighting']['lights'][0]['color'] = [0, 0, 0]
        expected['interiorLighting']['lights'][1]['color'] = [0, 0, 0]
        expected['environmentLighting'].update(minGain=0.01, fallbackGain=0.01)
        expected['layers'][1]['breath']['maxOpacity'] = 0.08
        for index in (1, 2, 3): expected['layers'][index]['lighting'] = True
        expected['layers'][2]['opacity'] = 0.7
        expected['layers'][3]['opacity'] = 0.5
        current = json.loads((ROOT / 'Data' / 'NativeOverlays/ncr-visor/motion-lab.json').read_text())
        self.assertEqual(current, expected)
        # Do not reduce structure coverage or alter the optical/NV/rain path.
        for layer in current['layers'][4:]: self.assertEqual(layer.get('opacity', 1), 1)
        self.assertEqual(current['layers'][0], old['layers'][0])
        self.assertEqual(current['motion'], old['motion'])
        self.assertEqual(current['motionGroups'], old['motionGroups'])

    def test_dark_scene_rig_is_dimmer_without_fading_structure(self):
        old = json.loads((ROOT / 'tests/fixtures/overlay-1.1.0.json').read_text())
        current = json.loads((ROOT / 'Data' / 'NativeOverlays/ncr-visor/motion-lab.json').read_text())
        def dark_rig(definition):
            rig = definition['interiorLighting']
            rgb = [v * definition['environmentLighting']['minGain'] for v in rig['ambient']]
            for light in rig['lights']:
                direction = light['direction']
                flat_ndl = max(0, direction[2] / sum(v*v for v in direction)**0.5)
                rgb = [v + flat_ndl*c for v, c in zip(rgb, light['color'])]
            return rgb
        for before, after in zip(dark_rig(old), dark_rig(current)):
            self.assertGreater(before, 0)
            self.assertGreater(after, 0)
            self.assertLess(after, before * 0.05)
        self.assertEqual(current['environmentLighting']['fallbackGain'], 0.01)
        self.assertEqual(current['environmentLighting']['maxGain'], 1)
        # Film responds to illumination, but its alpha is not used as a night fade.
        for layer in current['layers'][1:4]: self.assertTrue(layer['lighting'])

    def test_grease_rebalance_preserves_original_colour_blocks(self):
        data = (ROOT / 'Data/NativeOverlays/ranger-interior/glass-grime.dds').read_bytes()
        self.assertEqual(len(data), 19661648)
        self.assertEqual(data[84:88], b'DXT5')
        # Frozen 1.1.0 header + every RGB half-block, including all mip levels.
        self.assertEqual(hashlib.sha256(data[:128]).hexdigest(),
                         'be6577b9f4d7f567fd00d8be3b5bbd79a882e08417745da2ab3a46b91c8b6c57')
        colour = hashlib.sha256()
        for offset in range(128, len(data), 16): colour.update(data[offset+8:offset+16])
        self.assertEqual(colour.hexdigest(),
                         '3b07f3fca85072004eb58e7ac5e4f993a6ee5911c253f642fc7e97ca63011fe1')

    def test_rejects_changed_or_extra_overlay_resources(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / 'Data'
            manifest = json.loads(MANIFEST.read_text())
            for name in manifest['files']:
                target = data / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / 'Data' / name, target)
            extra = data / 'NativeOverlays/accidental-test.json'
            extra.write_text('{}')
            with self.assertRaises(ValueError): verify(data)
            extra.unlink()
            (data / manifest['definition']).write_text('{}')
            with self.assertRaises(ValueError): verify(data)

    def test_ba2_refuses_overlay_files_even_with_valid_quest_script(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / 'test.ba2'
            script = Path(tmp) / 'quest.pex'
            script.write_bytes(b'compiled script fixture')
            ba2.write_ba2(archive, [('Scripts/fcNCR_HandMeDown.pex', script.read_bytes()),
                                  ('NativeOverlays/ncr-visor/motion-lab.json', b'{}')])
            with self.assertRaises(ValueError): verify_archive(archive, script, script)


if __name__ == '__main__':
    unittest.main()
