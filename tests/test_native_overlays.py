"""Consumer integration checks: missing-DLL guard and loose artwork boundary."""
import json
import re
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from verify_overlays import verify, MANIFEST
from verify_archive import verify as verify_archive
from fo4tools import ba2
from make_visor_blood import dds_from_rgba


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
        self.assertIn('(>= version 50331648)', guard)
        self.assertIn('(< version 67108864)', guard)
        self.assertNotIn('(NativeOverlays.', guard)
        for version, accepted in [(-1, False), (0, False), (131072, False), (16777215, False),
                                  (16777216, False), (33554431, False), (33554432, False), (50331647, False),
                                  (50331648, True), (67108863, True), (67108864, False)]:
            self.assertEqual(50331648 <= version < 67108864, accepted)

    def test_only_public_api_is_used(self):
        source = (ROOT / 'scripts/fcNCR_HandMeDown.psl').read_text()
        api = (ROOT / 'third_party/native-overlays/scripts/Source/NativeOverlays.psc').read_text()
        exported = set(re.findall(r'\bFunction\s+(\w+)\s*\(', api, re.I))
        # 3.0 adds the three declarative-intent entry points; the count is pinned so
        # an accidental export cannot slip in unnoticed.
        self.assertEqual(len(exported), 31)
        self.assertLessEqual(set(re.findall(r'\(NativeOverlays\.(\w+)', source)), exported)

    def test_current_approved_loose_payload(self):
        manifest = verify(ROOT / 'Data')
        self.assertEqual(len(manifest['files']), 17)
        self.assertIn('NativeOverlays/ranger-interior/visor-blood-stamps.dds', manifest['files'])
        self.assertNotIn('NativeOverlays/ranger-interior/blood-flow.dds', manifest['files'])
        self.assertEqual(manifest['frameworkVersion'], '3.0.0')
        self.assertEqual(manifest['frameworkResources'], {})
        for name in ('droplets', 'rivulets'):
            self.assertIn(f'NativeOverlays/glass-fx/{name}.dds', manifest['files'])
        self.assertIn('F4SE/Plugins/NativeOverlays/steel-environment.dds', manifest['files'])
        for part in ('helmet', 'mask'):
            self.assertIn(f'NativeOverlays/ranger-interior/{part}-material-height-v1.dds', manifest['files'])

    def test_blood_stamp_atlas_has_four_shapes_and_downstream_space(self):
        data = (ROOT / 'Data/NativeOverlays/ranger-interior/visor-blood-stamps.dds').read_bytes()
        height, width = struct.unpack_from('<II', data, 12)
        self.assertEqual((width, height), (512, 768))
        alpha = data[131::4]
        shapes = []
        for index in range(4):
            x, y = index % 2 * 256, index // 2 * 384
            cell = bytes(alpha[(y + row) * width + x + col] for row in range(384) for col in range(256))
            self.assertGreater(max(cell[:256 * 256]), 0)
            self.assertEqual(max(cell[256 * 256:]), 0)
            shapes.append(cell)
        self.assertEqual(len(set(shapes)), 4)

    def test_blood_wet_region_is_soft_bounded_linear_data(self):
        data = (ROOT / 'Data/NativeOverlays/ranger-interior/visor-blood-stamps-wet.dds').read_bytes()
        height, width = struct.unpack_from('<II', data, 12)
        self.assertEqual((width, height), (512, 768))
        red = data[130::4]
        self.assertEqual(red, data[128::4])
        self.assertEqual(red, data[129::4])
        self.assertEqual(set(data[131::4]), {255})
        area = sum(v > 25 for v in red) / len(red)
        self.assertGreater(area, .1)
        # Dense local support is bounded by the small native stamp rectangle.
        self.assertLess(area, .99)
        self.assertTrue(any(0 < v < 255 for v in red))
        # Aiming-area placement is enforced by native stamp geometry, not baked here.

    def test_blood_dds_writer_preserves_top_down_rows_and_red_channel(self):
        class Pixels:
            size = (1, 2)
            def tobytes(self):
                return bytes((255, 0, 0, 255, 0, 0, 255, 128))
        data = dds_from_rgba(Pixels())
        self.assertEqual(data[128:], bytes((0, 0, 255, 255, 255, 0, 0, 128)))

    def test_visual_tuning_changes_only_requested_controls(self):
        old = json.loads((ROOT / 'tests/fixtures/overlay-1.1.0.json').read_text())
        expected = json.loads(json.dumps(old))
        expected['interiorLighting']['lights'][0]['color'] = [0, 0, 0]
        expected['interiorLighting']['lights'][1]['color'] = [0, 0, 0]
        expected['environmentLighting'].update(minGain=0.01, fallbackGain=0.01)
        expected['layers'][1]['breath']['maxOpacity'] = 0.08
        for index in (1, 2, 3): expected['layers'][index]['lighting'] = True
        expected['layers'].insert(4, {
            'texture': '../ranger-interior/visor-blood-stamps.dds',
            'opacity': 1.0, 'anchor': 'cover',
            'depth': 0.9, 'motionGroup': 'glass',
            'blood': {'maxOpacity': 0.7, 'threshold': 0.04, 'flow': True, 'flowSpeed': 0.45,
                      'flowMap': '../glass-fx/rivulets.dds', 'flowMask': '../ranger-interior/visor-blood-stamps-wet.dds', 'impactStamps': True, 'color': [0.3, 0.008, 0.01]}})
        expected['layers'][2]['opacity'] = 0.7
        expected['layers'][3]['opacity'] = 0.5
        expected['name'] = 'ncr-ranger-interior'
        expected['interiorLighting']['ambient'] = [0, 0, 0]
        expected['projection'] = {'referenceHorizontalFov': 80.0}
        expected['layers'][0]['glass'].update(dropletsMap='../glass-fx/droplets.dds', rivuletsMap='../glass-fx/rivulets.dds')
        for index, part, width, height in ((5, 'mask', 0.34488007241750246, 0.19399503794897302),
                                          (6, 'helmet', 0.3470716778153075, 0.19522780447624788)):
            expected['layers'][index]['materialMap'] = f'../ranger-interior/{part}-material-height-v1.dds'
            expected['layers'][index]['nightVisionGlow'] = {'strength': 1.1, 'radius': 0.5, 'specular': 0.02}
            expected['layers'][index]['directionalVisibility'] = {
                'encoding': 'height-atlas-v1', 'sourceSizeMetres': [width, height],
                'heightRangeMetres': 0.06, 'traceDistanceMetres': 0.032}
        # 3.0 moves camera/menu gating and framework effect data into the
        # definition. The lists mirror what the Papyrus script used to evaluate
        # itself; the layer blocks below are intentionally unchanged.
        expected['trigger'] = {
            'showWhen': ['camera:firstPerson'],
            'hideWhen': ['menu:PipboyMenu', 'menu:DialogueMenu', 'menu:TerminalMenu',
                         'menu:WorkshopMenu', 'menu:ExamineMenu', 'menu:ScopeMenu'],
            'fade': {'in': 0.2, 'out': 0.2}}
        expected['features'] = {
            'rain': {'enabled': True},
            'breathing': {'enabled': True, 'maxOpacity': 0.08},
            'blood': {'enabled': True},
            'nightVision': {'enabled': True}}
        expected['layers'][0]['glass']['neutralTintDuringNightVision'] = True
        expected['layers'][2]['sceneVisibility'] = {'minimumCoverage': 0.75, 'shadowAttenuation': 0.15}
        expected['layers'][3]['sceneVisibility'] = {'minimumCoverage': 0.45}
        current = json.loads((ROOT / 'Data' / 'NativeOverlays/ncr-visor/motion-lab.json').read_text())
        self.assertEqual(current, expected)
        # Do not reduce structure coverage, change grading or alter existing rain optics.
        for layer in current['layers'][5:]: self.assertEqual(layer.get('opacity', 1), 1)
        self.assertEqual(current['layers'][0]['glass']['refractionPixels'], old['layers'][0]['glass']['refractionPixels'])
        self.assertEqual(current['layers'][0]['texture'], old['layers'][0]['texture'])
        self.assertEqual(current['motion'], old['motion'])
        self.assertEqual(current['motionGroups'], old['motionGroups'])

    def test_overlay_transition_settle_is_event_driven(self):
        source = (ROOT / 'scripts/fcNCR_HandMeDown.psl').read_text()
        self.assertIn('(def Int TIMER_OVERLAY_SETTLE 4 :const true)', source)
        self.assertIn('(when (= aiTimerID TIMER_OVERLAY_SETTLE)\n      (refresh_overlay))', source)
        self.assertGreaterEqual(source.count('(StartTimer 0.15 TIMER_OVERLAY_SETTLE)'), 4)
        self.assertIn('(UnregisterForCameraState)', source)
        self.assertNotIn('(RegisterForCameraState)', source)
        self.assertNotIn('Game.GetCameraState', source)
        # Menu gating moved into the definition's trigger.hideWhen list, so the
        # script must no longer derive it (a second list could disagree).
        self.assertIn('[Bool wanted worn]', source)
        self.assertNotIn('overlay_menu_blocked', source)
        self.assertNotIn('GetMenuOpen', source)
        camera_handler = source.split('(defevent OnPlayerCameraState', 1)[1].split(';;', 1)[0]
        self.assertNotIn('refresh_overlay', camera_handler)
        self.assertNotIn('FadeInstanceOpacity', camera_handler)
        self.assertIn('(when overlay_refresh_again\n        (StartTimer 0.15 TIMER_OVERLAY_SETTLE))', source)
        self.assertIn('(StartTimer 30.0 TIMER_OVERLAY)', source)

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
            self.assertEqual(after, 0)
            self.assertLess(after, before * 0.05)
        self.assertEqual(current['environmentLighting']['fallbackGain'], 0.01)
        self.assertEqual(current['environmentLighting']['maxGain'], 1)
        # Film responds to illumination, but its alpha is not used as a night fade.
        for layer in current['layers'][1:4]: self.assertTrue(layer['lighting'])

    def test_authored_wear_has_full_bc3_mip_chain(self):
        for name, size in [('grime', (5120, 2880)), ('cracks', (2560, 1440))]:
            data = (ROOT / f'Data/NativeOverlays/ranger-interior/glass-{name}.dds').read_bytes()
            self.assertEqual(data[:4], b'DDS ')
            self.assertEqual(data[84:88], b'DXT5')
            h, w = struct.unpack_from('<II', data, 12)
            self.assertEqual((w, h), size)
            levels, = struct.unpack_from('<I', data, 28)
            expected = 128
            self.assertEqual(levels, max(size).bit_length())
            for _ in range(levels):
                expected += ((w+3)//4)*((h+3)//4)*16
                w, h = max(1, w//2), max(1, h//2)
            self.assertEqual(len(data), expected)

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
