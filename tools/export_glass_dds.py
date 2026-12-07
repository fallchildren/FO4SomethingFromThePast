#!/usr/bin/env python3
"""Export straight-alpha PNG to BC3 DDS with an explicit full NPOT mip chain.

ImageMagick can omit mipmaps for non-power-of-two input despite dds:mipmaps.
Encode each mip independently, validate it, and assemble a legacy DXT5 chain.
Requires Pillow + ImageMagick. No automatic source or installation replacement.
"""
import argparse
import struct
import subprocess
import tempfile
from pathlib import Path
from PIL import Image


def export(source, output):
    source, output = Path(source).resolve(), Path(output).resolve()
    if source == output or output.exists():
        raise ValueError('output must be a new file, distinct from source')
    with Image.open(source) as source_image:
        image = source_image.convert('RGBA')
    width, height = image.size
    payloads = []
    first_header = None
    with tempfile.TemporaryDirectory(prefix='ncr-glass-mips-') as tmp:
        tmp = Path(tmp)
        w, h = width, height
        while True:
            # RGBA resize filters in associated space internally to avoid dark
            # fringes, then returns straight RGB/alpha for the exported asset.
            mip = image if (w, h) == image.size else image.resize((w, h), Image.Resampling.LANCZOS)
            mip.save(tmp / 'mip.png')
            subprocess.run(['magick', str(tmp / 'mip.png'), '-define', 'dds:compression=dxt5',
                            '-define', 'dds:mipmaps=0', str(tmp / 'mip.dds')], check=True)
            data = (tmp / 'mip.dds').read_bytes()
            if data[:4] != b'DDS ' or data[84:88] != b'DXT5':
                raise ValueError('encoder did not produce legacy BC3 DDS')
            actual_h, actual_w = struct.unpack_from('<II', data, 12)
            expected = max(1, (w+3)//4) * max(1, (h+3)//4) * 16
            if (actual_w, actual_h) != (w, h) or len(data) != 128 + expected:
                raise ValueError(f'encoder changed mip dimensions/payload at {w}x{h}')
            if first_header is None:
                first_header = bytearray(data[:128])
            payloads.append(data[128:])
            if w == h == 1:
                break
            w, h = max(1, w//2), max(1, h//2)
    struct.pack_into('<I', first_header, 8, struct.unpack_from('<I', first_header, 8)[0] | 0x20000)
    struct.pack_into('<I', first_header, 28, len(payloads))
    struct.pack_into('<I', first_header, 108, struct.unpack_from('<I', first_header, 108)[0] | 0x400008)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(bytes(first_header) + b''.join(payloads))
    with Image.open(output) as decoded:
        decoded.load()
        if decoded.size != image.size:
            raise ValueError('assembled DDS failed decode/dimensions check')
    return len(payloads)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    print(f'{args.output}: {export(args.source, args.output)} mips')
