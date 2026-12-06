#!/usr/bin/env python3
"""Bake the visor blood texture.

The authentic look comes from the game's own screen-splatter atlas
(`Textures/Effects/BloodSplatter_atlas_d.DDS`, DXT5, 512x512, four directional
tiles). Our layer schema has no UV sub-rect, so the tiles are composited onto a
16:9 canvas at natural scale instead of being stretched into a square.

Provenance: art derives from Fallout 4, which the installer already requires.
Without `--atlas` the generator falls back to deterministic procedural splatter
for development previews. Reproducing/checking the shipped atlas-derived asset
byte-for-byte requires `--atlas`; the fallback is not the shipped composition.

Usage:
  python3 tools/make_visor_blood.py --atlas /path/to/extracted/BloodSplatter_atlas_d.DDS
  python3 tools/make_visor_blood.py --check [--atlas ...]
"""
from __future__ import annotations

import argparse
import hashlib
import random
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "Data/NativeOverlays/ranger-interior/visor-blood.dds"
WIDTH, HEIGHT = 1024, 576


def load_atlas(path: Path):
    from PIL import Image

    atlas = Image.open(path).convert("RGBA")
    if atlas.size != (512, 512):
        raise SystemExit(f"unexpected atlas size {atlas.size}, expected 512x512")
    return atlas


def tile(atlas, column: int, row: int):
    return atlas.crop((column * 256, row * 256, column * 256 + 256, row * 256 + 256))


def compose(atlas) -> "object":
    """One edge hit and a faint countermark; leave the aiming area clean.

    This complements (rather than duplicates) the engine's own first-person
    splatter. Retain the game's irregular silhouettes and internal dry gaps.
    """
    from PIL import Image

    canvas = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    # (tile column, row, size, left, top, mirror horizontally, alpha gain)
    placements = [
        (0, 0, 280, -40, -70, False, 0.85),  # clipped upper-left edge hit
        (1, 1, 180, 855, 360, True, 0.45),   # much quieter lower-right echo
    ]
    for column, row, size, left, top, mirror, gain in placements:
        piece = tile(atlas, column, row).resize((size, size), Image.Resampling.LANCZOS)
        if mirror:
            piece = piece.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        piece.putalpha(piece.getchannel("A").point(lambda a: round(a * gain)))
        canvas.alpha_composite(piece, (left, top))
    return canvas


def splatter(size: int, seed: int) -> bytes:
    """Procedural fallback, unchanged behaviour from the first version."""
    rng = random.Random(seed)
    coverage = [[0.0] * size for _ in range(size)]

    def blob(cx: float, cy: float, radius: float, strength: float) -> None:
        x0, x1 = max(0, int(cx - radius)), min(size - 1, int(cx + radius))
        y0, y1 = max(0, int(cy - radius)), min(size - 1, int(cy + radius))
        inverse = 1.0 / max(radius * radius, 1e-6)
        for y in range(y0, y1 + 1):
            dy = y - cy
            for x in range(x0, x1 + 1):
                dx = x - cx
                distance = (dx * dx + dy * dy) * inverse
                if distance >= 1.0:
                    continue
                row = coverage[y]
                if row[x] < 1.0:
                    row[x] = min(1.0, row[x] + (1.0 - distance) ** 2 * strength)

    for _ in range(26):
        blob(rng.uniform(0, size), rng.uniform(0, size), rng.uniform(size / 26, size / 9), rng.uniform(0.55, 0.95))
    for _ in range(420):
        blob(rng.uniform(0, size), rng.uniform(0, size), rng.uniform(1.5, 7.0), rng.uniform(0.35, 0.85))
    rows = bytearray(size * size * 4)
    offset = 0
    for y in range(size):
        for x in range(size):
            alpha = coverage[y][x]
            if alpha > 0.012:
                shade = 0.65 + 0.35 * alpha
                red, green, blue = int(96 * shade), int(26 * shade), int(18 * shade)
                # BGRA in memory to match the A8R8G8B8 header.
                rows[offset : offset + 4] = bytes((blue, green, red, int(alpha * 235)))
            offset += 4
    return bytes(rows)


def dds_header(width: int, height: int) -> bytes:
    """128-byte DDS header for uncompressed 32-bit BGRA with alpha."""
    pixel_format = struct.pack("<II4sIIIII", 32, 0x41, b"\0\0\0\0", 32,
                               0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000)
    header = struct.pack("<4sIIIIII", b"DDS ", 124, 0x0000100F, height, width,
                         width * 4, 0) + struct.pack("<I", 0) + bytes(44)
    return header + pixel_format + struct.pack("<IIIII", 0x1000, 0, 0, 0, 0)


def dds_from_rgba(image) -> bytes:
    """Uncompressed A8R8G8B8, DDS top-down rows, no mips."""
    width, height = image.size
    pixels = image.tobytes()
    rows = bytearray()
    for y in range(height):
        start = y * width * 4
        chunk = bytearray(pixels[start : start + width * 4])
        # The header declares A8R8G8B8 (BGR in memory), so swap R and B;
        # otherwise DirectXTex reads red as blue.
        chunk[0::4], chunk[2::4] = chunk[2::4], chunk[0::4]
        rows += chunk
    return dds_header(width, height) + bytes(rows)


def build(atlas_path: Path | None, seed: int) -> bytes:
    if atlas_path:
        return dds_from_rgba(compose(load_atlas(atlas_path)))
    size = 1024
    return dds_header(size, size) + splatter(size, seed)


def build_flow_mask():
    """Soft downstream support; static colour/alpha and source pixels stay intact."""
    from PIL import Image, ImageChops, ImageFilter
    alpha = Image.open(OUT).convert('RGBA').getchannel('A')
    alpha = alpha.point(lambda a: 0 if a < 12 else min(255, a * 3))
    wide = alpha.filter(ImageFilter.MaxFilter(33))
    mask = Image.new('L', alpha.size)
    for down in range(0, 225, 16):
        shifted = Image.new('L', alpha.size)
        shifted.paste(wide.point(lambda a: round(a * (1 - down / 280))), (0, down))
        mask = ImageChops.lighter(mask, shifted)
    mask = mask.filter(ImageFilter.GaussianBlur(6))
    return dds_from_rgba(Image.merge('RGBA', (mask, mask, mask, Image.new('L', alpha.size, 255))))


def build_stamps(atlas_path):
    """Four uncut native shapes; each 256x384 cell reserves downward runoff space."""
    from PIL import Image
    if not atlas_path:
        raise SystemExit('--stamp-atlas requires --atlas')
    source = load_atlas(atlas_path)
    result = Image.new('RGBA', (512, 768))
    for index in range(4):
        result.alpha_composite(tile(source, index % 2, index // 2),
                               (index % 2 * 256, index // 2 * 384))
    return dds_from_rgba(result)


def build_stamp_mask():
    from PIL import Image, ImageChops, ImageFilter
    source = Image.open(OUT.with_name('visor-blood-stamps.dds')).convert('RGBA')
    result = Image.new('RGBA', source.size, (0, 0, 0, 255))
    for index in range(4):
        x, y = index % 2 * 256, index // 2 * 384
        alpha = source.crop((x, y, x + 256, y + 384)).getchannel('A')
        alpha = alpha.point(lambda a: 0 if a < 12 else min(255, a * 3))
        wide = alpha.filter(ImageFilter.MaxFilter(15))
        mask = Image.new('L', alpha.size)
        for down in range(0, 145, 12):
            shifted = Image.new('L', alpha.size)
            shifted.paste(wide.point(lambda a: round(a * (1 - down / 200))), (0, down))
            mask = ImageChops.lighter(mask, shifted)
        mask = mask.filter(ImageFilter.GaussianBlur(3))
        result.paste(Image.merge('RGBA', (mask, mask, mask, Image.new('L', mask.size, 255))), (x, y))
    return dds_from_rgba(result)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--atlas", type=Path, default=None,
                        help="extracted Textures/Effects/BloodSplatter_atlas_d.DDS")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--flow-mask", action="store_true", help="derive linear downstream wet mask from the existing splash")
    parser.add_argument('--stamp-atlas', action='store_true')
    parser.add_argument('--stamp-mask', action='store_true')
    args = parser.parse_args()
    if sum((args.flow_mask, args.stamp_atlas, args.stamp_mask)) > 1:
        parser.error('choose only one output mode')
    if args.atlas and not args.atlas.is_file():
        raise SystemExit(f"atlas not found: {args.atlas}")
    try:
        data = (build_stamps(args.atlas) if args.stamp_atlas else build_stamp_mask() if args.stamp_mask
                else build_flow_mask() if args.flow_mask else build(args.atlas, args.seed))
    except ImportError:
        print("Pillow is required for --atlas", file=sys.stderr)
        return 2
    target = (OUT.with_name('visor-blood-stamps.dds') if args.stamp_atlas else
              OUT.with_name('visor-blood-stamps-wet.dds') if args.stamp_mask else
              OUT.with_name('visor-blood-wet.dds') if args.flow_mask else OUT)
    digest = hashlib.sha256(data).hexdigest()
    if args.check:
        current = target.read_bytes() if target.is_file() else b""
        if current != data:
            print(f"{target.relative_to(ROOT)} is stale (expected {digest})", file=sys.stderr)
            return 1
        print(f"visor blood current: {len(data)} bytes sha256={digest}")
        return 0
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    print(f"wrote {target.relative_to(ROOT)} {len(data)} bytes sha256={digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
