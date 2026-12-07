"""Female decal texture-set relocation and invalid-link regression controls."""
import hashlib
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fo4tools import ba2, nif

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from restore_helmet_decals import _relocate_decal_shader
from verify_decal_meshes import verify
import verify_archive as archive_checks


class DecalMeshTests(unittest.TestCase):
    def test_shader_relocation_for_male_female_and_world_numbering(self):
        for label, source, target in (('male', 27, 27), ('female', 25, 27), ('world', 12, 12)):
            with self.subTest(layout=label):
                shader = bytearray(140)
                struct.pack_into('<I', shader, 4, 16)
                struct.pack_into('<i', shader, 12, -1)
                struct.pack_into('<I', shader, 40, source)
                shader[44:] = bytes(range(96))
                result = _relocate_decal_shader(shader, source, target, 18)
                self.assertEqual(struct.unpack_from('<I', result, 4)[0], 18)
                self.assertEqual(struct.unpack_from('<I', result, 40)[0], target)
                restored = bytearray(result)
                restored[4:8] = shader[4:8]
                restored[40:44] = shader[40:44]
                self.assertEqual(restored, shader, 'do not alter other shader fields')

    def test_shader_relocation_rejects_unreviewed_layouts(self):
        shader = bytearray(140)
        struct.pack_into('<i', shader, 12, -1)
        struct.pack_into('<I', shader, 40, 25)
        extra = bytearray(shader); struct.pack_into('<I', extra, 8, 1)
        controller = bytearray(shader); struct.pack_into('<i', controller, 12, 5)
        wrong_link = bytearray(shader); struct.pack_into('<I', wrong_link, 40, 23)
        for raw in (b'', shader[:43], extra, controller, wrong_link):
            with self.subTest(raw=bytes(raw[:16])), self.assertRaises(ValueError):
                _relocate_decal_shader(raw, 25, 27, 18)

    def test_rejects_the_shipped_wrong_type_even_though_index_is_in_range(self):
        path = ROOT / 'Data/Meshes/fcNCR/ReduxHelmetDecalsF.nif'
        mesh = nif.Nif(path)
        try:
            self.assertEqual(mesh.blocks[26][0], 'BSLightingShaderProperty')
            self.assertEqual(mesh.blocks[25][0], 'BSSkin::BoneData')
            self.assertEqual(mesh.blocks[27][0], 'BSShaderTextureSet')
            offset = mesh.blocks[26][1] + 40
        finally:
            mesh.f.close()
        corrected = path.read_bytes()
        self.assertEqual(struct.unpack_from('<I', corrected, offset)[0], 27)
        bad = bytearray(corrected); struct.pack_into('<I', bad, offset, 25)
        # This reverse edit reconstructs the exact female NIF shipped in 1.1.0:
        # the fix must not alter geometry, bounds, transforms or any other byte.
        self.assertEqual(hashlib.sha256(bad).hexdigest(),
                         'a55784230eff9d850a0e040c1f4acb3f91848a0de04adbfb3c91c2a9e4ab5f7f')
        with tempfile.TemporaryDirectory() as tmp:
            candidate = Path(tmp) / 'bad-female.nif'; candidate.write_bytes(bad)
            with self.assertRaisesRegex(ValueError, r'shader 26 texture set.*25.*BSSkin::BoneData'):
                verify(candidate)

    def test_archive_rejects_a_bad_link_even_when_canonical_bytes_match(self):
        female = ROOT / 'Data/Meshes/fcNCR/ReduxHelmetDecalsF.nif'
        mesh = nif.Nif(female)
        try:
            offset = mesh.blocks[26][1] + 40
        finally:
            mesh.f.close()
        bad = bytearray(female.read_bytes()); struct.pack_into('<I', bad, offset, 25)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script = root / 'fixture.pex'; script.write_bytes(b'compiled script fixture')
            files = [('Scripts/fcNCR_HandMeDown.pex', script.read_bytes()),
                     ('Scripts/fcNCR_RecordingScene.pex', script.read_bytes())]
            for name in archive_checks.ARCHIVE_RESOURCES:
                raw = bytes(bad) if name.endswith('ReduxHelmetDecalsF.nif') else (ROOT / 'Data' / name).read_bytes()
                source = root / 'Data' / name
                source.parent.mkdir(parents=True, exist_ok=True); source.write_bytes(raw)
                files.append((name, raw))
            archive = root / 'bad-main.ba2'; ba2.write_ba2(archive, files)
            with patch.object(archive_checks, 'ROOT', root):
                with self.assertRaisesRegex(ValueError, r'shader 26 texture set.*BSSkin::BoneData'):
                    archive_checks.verify(archive, script, script)


if __name__ == '__main__':
    unittest.main()
