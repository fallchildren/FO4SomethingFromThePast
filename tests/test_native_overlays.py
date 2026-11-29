"""Consumer integration checks: missing-DLL guard and loose artwork boundary."""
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
