"""Verify Main BA2: quest/recording PEX, decal meshes, visor materials and music.

NativeOverlays JSON/DDS/config must remain loose. Framework runtime files are
never part of the NCR package, whether loose or archived.
"""
import struct
import sys
import tempfile
from pathlib import Path
from fo4tools import ba2
from verify_decal_meshes import verify as verify_decal_mesh
from verify_visor_materials import COLOURS, verify as verify_visor_materials

ROOT = Path(__file__).resolve().parents[1]
RESOURCES = ('Meshes/fcNCR/ReduxHelmetDecals.nif',
             'Meshes/fcNCR/ReduxHelmetDecalsF.nif',
             'Meshes/fcNCR/ReduxHelmetDecalsGO.nif',
             'Sound/FX/fcNCR/courier-recording.wav')
# Keep RESOURCES as the mesh/audio asset-manifest boundary.
ARCHIVE_RESOURCES = RESOURCES + tuple(
    f'materials/Armor/NVRL/NVRVisorGlow_{colour}.bgsm' for colour in COLOURS)


def verify(archive, script, scene_script):
    with Path(archive).open('rb') as stream:
        if struct.unpack('<4sI4s', stream.read(12)) != (b'BTDX', 1, b'GNRL'):
            raise ValueError('Release Main BA2 must be GNRL version 1')
    expected = {'Scripts/fcNCR_HandMeDown.pex': Path(script),
                'Scripts/fcNCR_RecordingScene.pex': Path(scene_script)}
    expected.update({name: ROOT / 'Data' / name for name in ARCHIVE_RESOURCES})
    names = ba2.list_names(archive)
    if len(names) != len(expected) or set(names) != set(expected):
        raise ValueError(f'Unexpected archive contents: {names}')
    with tempfile.TemporaryDirectory() as tmp:
        ba2.extract_all(archive, tmp)
        for name, source in expected.items():
            extracted = Path(tmp) / name
            if extracted.read_bytes() != source.read_bytes():
                raise ValueError('Archived payload differs from canonical input: ' + name)
            if name.endswith('.nif'):
                verify_decal_mesh(extracted)
        verify_visor_materials(Path(tmp))
    print('Verified Main BA2: exactly two PEX, three decal meshes, seven visor materials and music; no NativeOverlays resources')


if __name__ == '__main__':
    verify(*sys.argv[1:])
