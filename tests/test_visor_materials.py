import contextlib
import io
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from verify_visor_materials import COLOURS, DIRECTORY, ROOT, encoded_path, verify


class VisorMaterialsTests(unittest.TestCase):
    def checked(self, data):
        with contextlib.redirect_stdout(io.StringIO()):
            verify(data)

    def test_shipped_materials(self):
        self.checked(ROOT / 'Data')

    def test_staged_copy_and_rejected_regressions(self):
        with tempfile.TemporaryDirectory() as temp:
            data = Path(temp)
            shutil.copytree(ROOT / 'Data' / DIRECTORY, data / DIRECTORY)
            self.checked(data)
            red = data / DIRECTORY / 'NVRVisorGlow_DefaultRed.bgsm'
            original = red.read_bytes()
            cases = [
                original.replace(encoded_path('Erynture/ReduxRanger/helmet_d.dds'),
                                 encoded_path('f4nv/armor/combatranger/helmet_d.dds')),
                original.replace(encoded_path('Erynture/ReduxRanger/helmet_n.dds'),
                                 b'\x01\0\0\0Erynture/ReduxRanger/helmet_n.dds\0'),
                b'BGEM' + original[4:],
            ]
            for broken in cases:
                red.write_bytes(broken)
                with self.assertRaises(ValueError):
                    self.checked(data)
            red.write_bytes(original)
            red.unlink()
            with self.assertRaises(ValueError):
                self.checked(data)

    def test_other_colours_keep_custom_diffuse(self):
        for colour in COLOURS:
            if colour == 'DefaultRed':
                continue
            raw = (ROOT / 'Data' / DIRECTORY / f'NVRVisorGlow_{colour}.bgsm').read_bytes()
            self.assertNotIn(encoded_path('Erynture/ReduxRanger/helmet_d.dds'), raw)
            self.assertIn(encoded_path(f'armor/NVRL/NVRHLVisor_CustomColour{colour}_d.dds'), raw)


if __name__ == '__main__':
    unittest.main()
