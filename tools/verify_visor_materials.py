#!/usr/bin/env python3
"""Check the seven Enhanced visor material overrides for Redux texture paths.

These are copies of Enhanced's BGSMs, not replacement shader settings: only the
length-prefixed F4NV helmet texture strings were redirected. Custom colour,
glow, cubemap and material values remain those authored by Enhanced.
"""
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
COLOURS = ('DefaultRed', 'Blue', 'Bright', 'Green', 'Orange', 'Purple', 'Yellow')
DIRECTORY = Path('materials/Armor/NVRL')


def encoded_path(path):
    value = path.encode('ascii') + b'\0'
    return struct.pack('<I', len(value)) + value


def verify(data):
    data = Path(data)
    directory = data / DIRECTORY
    expected = {f'NVRVisorGlow_{colour}.bgsm' for colour in COLOURS}
    actual = {p.name for p in directory.glob('*.bgsm')}
    if actual != expected:
        raise ValueError('Missing/unexpected visor materials: ' + repr(actual ^ expected))
    for colour in COLOURS:
        path = directory / f'NVRVisorGlow_{colour}.bgsm'
        raw = path.read_bytes()
        if raw[:8] != b'BGSM\x02\0\0\0':
            raise ValueError(f'Unexpected BGSM header: {path}')
        if b'f4nv/armor/combatranger/' in raw.lower():
            raise ValueError(f'Original F4NV helmet dependency remains: {path}')
        diffuse = ('Erynture/ReduxRanger/helmet_d.dds' if colour == 'DefaultRed'
                   else f'armor/NVRL/NVRHLVisor_CustomColour{colour}_d.dds')
        for texture in (diffuse, 'Erynture/ReduxRanger/helmet_n.dds',
                        'Erynture/ReduxRanger/helmet_s.dds',
                        'armor/NVRL/NVRVisorGlowMain_g.dds',
                        'Shared/Cubemaps/mipblur_DefaultOutside1.dds'):
            if raw.count(encoded_path(texture)) != 1:
                raise ValueError(f'Missing/malformed length-prefixed texture {texture}: {path}')
    print('Verified 7 Redux-compatible visor material overrides')


if __name__ == '__main__':
    verify(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'Data')
