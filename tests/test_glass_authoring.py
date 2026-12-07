"""Developer-only authoring checks; Pillow/numpy are optional for other tests."""
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
try:
    import numpy as np
    from PIL import Image
    sys.path.insert(0, str(TOOLS))
    import preview_glass_authoring as author
    import export_glass_dds as dds
    AVAILABLE = True
except ImportError:
    AVAILABLE = False


@unittest.skipUnless(AVAILABLE, 'developer preview requires Pillow and numpy')
class GlassAuthoring(unittest.TestCase):
    def test_alpha_curve_and_straight_rgb(self):
        image = Image.new('RGBA', (256, 1))
        image.putdata([(90, 60, 30, a) for a in range(256)])
        result = np.asarray(author.reauthor(image, 4, 1))
        self.assertTrue(np.all(result[0, :, :3] == [90, 60, 30]))
        self.assertEqual(int(result[0, 0, 3]), 0)
        self.assertEqual(int(result[0, -1, 3]), 255)
        self.assertTrue(np.all(np.diff(result[0, :, 3].astype(int)) >= 0))

    def test_colour_gain_does_not_change_alpha(self):
        image = Image.new('RGBA', (1, 1), (64, 80, 100, 32))
        value = author.reauthor(image, 1, 3).getpixel((0, 0))
        self.assertEqual(value[3], 32)
        self.assertGreater(value[0], 64)

    def test_output_cannot_overwrite_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / 'Data'
            data.mkdir()
            with self.assertRaises(ValueError):
                author.study(data, data / 'generated')
            self.assertEqual(list(data.iterdir()), [])

    def test_preview_contrast_bound(self):
        image = Image.new('RGBA', (8, 8), (230, 25, 10, 180))
        for value in [0, .0001, .0015, .005, .1, 1]:
            scene = np.full((8, 8, 3), value, dtype=np.float32)
            result = author.composite(image, scene, scene, .7, .75)
            self.assertLessEqual(float(np.abs(result-scene).max()), value * .25 + .0008 + 1e-6)

    @unittest.skipUnless(shutil.which('magick'), 'DDS authoring needs ImageMagick')
    def test_npot_mips_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            source, output = Path(tmp)/'input.png', Path(tmp)/'output.dds'
            Image.new('RGBA', (20, 12), (90, 60, 30, 80)).save(source)
            self.assertEqual(dds.export(source, output), 5)
            blob = output.read_bytes()
            self.assertEqual(struct.unpack_from('<I', blob, 28)[0], 5)
            w, h, expected = 20, 12, 128
            while True:
                expected += max(1, (w+3)//4)*max(1, (h+3)//4)*16
                if w == h == 1:
                    break
                w, h = max(1,w//2), max(1,h//2)
            self.assertEqual(len(blob), expected)
            with Image.open(output) as decoded:
                self.assertEqual(decoded.size, (20,12))
            with self.assertRaises(ValueError):
                dds.export(source, output)
            self.assertEqual(output.read_bytes(), blob)


if __name__ == '__main__':
    unittest.main()
