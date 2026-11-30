"""Validate the typed shape/shader links in NCR's owned FO4 compatibility NIFs.

This is a bounded resource check, not a general NIF validator or gameplay proof.
"""
import struct
import sys
from pathlib import Path
from fo4tools import nif

ROOT = Path(__file__).resolve().parents[1]


def verify(path):
    mesh = nif.Nif(path)
    try:
        def require(ref, kind, context, optional=False):
            if optional and ref == -1:
                return
            actual = mesh.blocks[ref][0] if 0 <= ref < len(mesh.blocks) else 'invalid index'
            if actual != kind:
                raise ValueError(f'{Path(path).name}: {context} points to {ref} ({actual}), expected {kind}')

        shaders = 0
        for index, (kind, _, _) in enumerate(mesh.blocks):
            block = mesh.block_data(index)
            if kind in {'BSTriShape', 'BSSubIndexTriShape'}:
                av, *_ = mesh.parse_av(index)
                skin, shader, alpha = struct.unpack_from('<3i', block, av + 16)
                require(skin, 'BSSkin::Instance', f'shape {index} skin', optional=True)
                require(shader, 'BSLightingShaderProperty', f'shape {index} shader')
                require(alpha, 'NiAlphaProperty', f'shape {index} alpha', optional=True)
            elif kind == 'BSLightingShaderProperty':
                # Owned FO4/BS130 shaders have no extra data or controllers.
                # Reject unfamiliar layouts rather than treating another word as a link.
                if len(block) < 44 or struct.unpack_from('<Ii', block, 8) != (0, -1):
                    raise ValueError(f'{Path(path).name}: unsupported shader {index} layout')
                texture_set, = struct.unpack_from('<i', block, 40)
                require(texture_set, 'BSShaderTextureSet', f'shader {index} texture set')
                shaders += 1
        if not shaders:
            raise ValueError(f'{Path(path).name}: no lighting shaders found')
        return shaders
    finally:
        mesh.f.close()


if __name__ == '__main__':
    paths = sys.argv[1:] or [ROOT / f'Data/Meshes/fcNCR/ReduxHelmetDecals{s}.nif' for s in ('', 'F', 'GO')]
    for path in paths:
        print(f'Verified typed shape/shader links: {Path(path).name}; {verify(path)} shaders')
