#!/usr/bin/env python3
"""Preview a masked, matte olive trim treatment without modifying game assets."""

import argparse
import struct
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from export_glass_dds import export


def smooth(low, high, value):
    t = np.clip((value - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def noise(rng, width, height, pitch_x, pitch_y):
    size = (max(2, width // pitch_x), max(2, height // pitch_y))
    field = Image.fromarray(rng.standard_normal(size[::-1]).astype(np.float32))
    return np.asarray(field.resize((width, height), Image.Resampling.BICUBIC))


def texture_trim(rgba, top, review=False):
    """Edit only opaque olive near the aperture edge, not the metal or glass."""
    result = rgba.copy()
    h, w = rgba.shape[:2]
    y0 = 0 if top else max(0, h - 720)
    y1 = min(h, 520) if top else h
    band = rgba[y0:y1]
    alpha = band[:, :, 3]
    opaque = alpha >= 128
    edge = (len(band) - 1 - opaque[::-1].argmax(axis=0)) if top else opaque.argmax(axis=0)
    rows = np.arange(len(band))[:, None]
    depth = edge - rows if top else rows - edge
    rgb = band[:, :, :3].astype(np.float32)
    r, g, b = rgb.transpose(2, 0, 1)
    mask = (smooth(3, 10, depth) * (1 - smooth(87, 100, depth)) *
            smooth(40, 54, g) * (1 - smooth(80, 95, g)) *
            smooth(-4, 1, g - r) * smooth(5, 11, g - b) *
            (1 - smooth(10, 17, r - g)) * (alpha == 255) * opaque.any(axis=0))
    rng = np.random.default_rng(216 if top else 217)
    shape = (w, len(band))
    mottling = noise(rng, *shape, 84, 40)
    grain = noise(rng, *shape, 7, 5)
    flecks = noise(rng, *shape, 18, 8)
    edge_wear = np.exp(-((depth - 16) / 8) ** 2) * smooth(0.35, 1.65, flecks)
    value = np.clip(3.2 * mottling + 3.8 * grain + 1.5 * flecks, -12, 12) + 5.5 * edge_wear
    olive_variation = np.clip(mottling, -2, 2)[:, :, None] * np.array([.65, .25, -.4])
    if review:
        # Mid-scale finish survives the in-game downsample. Fine grain remains
        # secondary; don't simply amplify the noise in the first study.
        medium = noise(rng, *shape, 34, 20)
        wear = smooth(.15, 1.35, flecks + .45 * medium)
        value = np.clip(5.5 * mottling + 5.0 * medium + 2.5 * grain + 5 * wear, -15, 20)
        olive_variation = olive_variation + np.array([4.5, 6.0, 3.0])
        # Soften the olive/metal seam on the colour texture only. Keep the
        # transparent aperture, silhouette and all distant hardware intact.
        blur = np.asarray(Image.fromarray(band[:, :, :3]).filter(ImageFilter.GaussianBlur(2.2)), dtype=np.float32)
        transition = (smooth(42, 59, depth) * (1 - smooth(95, 116, depth)) *
                      (alpha == 255) * opaque.any(axis=0))[:, :, None]
        chroma_boundary = smooth(2.0, 6.0, np.abs((g-b) - (blur[:,:,1]-blur[:,:,2])))[:, :, None]
        seam = transition * chroma_boundary * .55
        colour = rgb + (blur-rgb)*seam + mask[:, :, None] * (value[:, :, None] + olive_variation)
        edited_region = (mask > 0) | (seam[:, :, 0] > 0)
    else:
        colour = rgb + mask[:, :, None] * (value[:, :, None] + olive_variation)
        edited_region = mask > 0
    result[y0:y1, :, :3] = np.rint(np.clip(colour, 0, 255)).astype(np.uint8)
    assert np.array_equal(result[:, :, 3], rgba[:, :, 3])
    assert not np.any(result[y0:y1][~edited_region] != band[~edited_region])
    return result


def merge_dds(original_path, png_path, output_path):
    """Keep the original BC3 alpha blocks and unrelated RGB blocks at every mip."""
    with tempfile.TemporaryDirectory(prefix='ncr-olive-rim-') as tmp:
        encoded_path = Path(tmp) / 'candidate.dds'
        export(png_path, encoded_path)
        encoded = encoded_path.read_bytes()
    original = original_path.read_bytes()
    assert original[:4] == encoded[:4] == b'DDS '
    assert original[84:88] == encoded[84:88] == b'DXT5'
    assert original[12:20] == encoded[12:20] and original[28:32] == encoded[28:32]
    assert len(original) == len(encoded)
    width, height = Image.open(original_path).size
    before = Image.open(original_path).convert('RGBA')
    after = Image.open(png_path).convert('RGBA')
    patched = bytearray(original)
    offset = 128
    w, h = width, height
    for level in range(struct.unpack_from('<I', original, 28)[0]):
        def mip(image):
            return np.asarray(image if level == 0 else image.resize((w, h), Image.Resampling.LANCZOS))

        a, b = mip(before), mip(after)
        assert np.array_equal(a[:, :, 3], b[:, :, 3])
        changed = np.any(a[:, :, :3] != b[:, :, :3], axis=2)
        bw, bh = (w + 3) // 4, (h + 3) // 4
        blocks = np.pad(changed, ((0, bh * 4 - h), (0, bw * 4 - w))).reshape(bh, 4, bw, 4).any(axis=(1, 3)).ravel()
        count = bw * bh
        dst = np.frombuffer(patched, dtype=np.uint8, count=count * 16, offset=offset).reshape(count, 16)
        src = np.frombuffer(encoded, dtype=np.uint8, count=count * 16, offset=offset).reshape(count, 16)
        old = np.frombuffer(original, dtype=np.uint8, count=count * 16, offset=offset).reshape(count, 16)
        dst[blocks, 8:] = src[blocks, 8:]
        assert np.array_equal(dst[:, :8], old[:, :8]) and np.array_equal(dst[~blocks], old[~blocks])
        offset += count * 16
        w, h = max(1, w // 2), max(1, h // 2)
    assert offset == len(original) and patched != original
    output_path.write_bytes(patched)
    decoded = Image.open(output_path).convert('RGBA')
    assert decoded.size == before.size and decoded.getchannel('A').tobytes() == before.getchannel('A').tobytes()
    return decoded


def refine_material(source, output):
    """Reduce noisy hot highlights without touching the height or AO channels."""
    original = source.read_bytes()
    assert original[:4] == b'DDS ' and original[84:88] == b'DX10'
    assert struct.unpack_from('<5I', original, 128) == (28, 3, 0, 1, 0)
    h, w = struct.unpack_from('<II', original, 12)
    levels, = struct.unpack_from('<I', original, 28)
    assert (w, h, levels) == (2560, 2880, 12)
    patched = bytearray(original)
    offset = 148
    for level in range(levels):
        count = w * h * 4
        before = np.frombuffer(original, dtype=np.uint8, count=count, offset=offset).reshape(h, w, 4)
        after = np.frombuffer(patched, dtype=np.uint8, count=count, offset=offset).reshape(h, w, 4)
        # The lower half is geometry, not material; don't blur across the join.
        material = before[:h//2] if h > 1 else before[:0]
        if material.size:
            spec = material[:, :, 0].astype(np.float32)
            gloss = material[:, :, 1].astype(np.float32)
            # Select authored metal response, not the matte trim or dark straps.
            metal = smooth(49, 77, spec) * smooth(72, 110, gloss)
            radius = max(.65, 1.65 / (2 ** level))
            spec_blur, gloss_blur = (np.asarray(Image.fromarray(channel).filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32)
                                    for channel in (material[:, :, 0], material[:, :, 1]))
            # Preserve the read of ridges/pitting, but broaden sharp highlights.
            new_spec = spec + metal * (.40*(spec_blur-spec) - .13*spec)
            new_gloss = gloss + metal * (.54*(gloss_blur-gloss) - .20*(gloss-64))
            after[:len(material), :, :2] = np.rint(np.clip(np.stack((new_spec, new_gloss), axis=-1), 0, 255)).astype(np.uint8)
        assert np.array_equal(before[:, :, 2:], after[:, :, 2:])
        assert np.array_equal(before[h//2:], after[h//2:])
        offset += count
        w, h = max(1, w//2), max(1, h//2)
    assert offset == len(original) and patched != original
    output.write_bytes(patched)
    with Image.open(output) as image:
        image.load()
        assert image.size == (2560, 2880)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Directory containing the two original DDS albedos')
    parser.add_argument('output', type=Path, help='Distinct staging directory for preview and candidates')
    parser.add_argument('--dds', action='store_true', help='Also export BC3 candidates in staging')
    parser.add_argument('--frame-review', action='store_true', help='Stronger olive, softer seams, and material-only highlight refinement')
    args = parser.parse_args()
    if args.source.resolve() == args.output.resolve():
        parser.error('output must be separate from the source directory')
    args.output.mkdir(parents=True, exist_ok=True)
    crops = []
    for name, top in [('brow', True), ('interior', False)]:
        path = args.source / f'{name}-albedo.dds'
        original = np.asarray(Image.open(path).convert('RGBA'))
        edited = texture_trim(original, top, review=args.frame_review)
        changed = np.any(original != edited, axis=2)
        print(f'{name}: {np.count_nonzero(changed):,} RGB texels changed; alpha unchanged')
        png = args.output / f'{name}-albedo.candidate.png'
        Image.fromarray(edited).save(png)
        if args.dds:
            edited = np.asarray(merge_dds(path, png, args.output / path.name))
        h, w = original.shape[:2]
        rect = (w // 2 - 460, 275, w // 2 + 460, 410) if top else (w // 2 - 460, h - 605, w // 2 + 460, h - 470)
        crops.append((name, [Image.fromarray(img).crop(rect) for img in (original, edited)]))
    board = Image.new('RGB', (968, 647), (32, 34, 36))
    draw = ImageDraw.Draw(board)
    for i, (name, images) in enumerate(crops):
        for j, img in enumerate(images):
            y = 16 + (i * 2 + j) * 157
            draw.text((24, y), f'{name.upper()}  /  {"MATTE OLIVE STUDY" if j else "ORIGINAL"}', fill=(225, 228, 223))
            board.paste(img, (24, y + 18), img)
    board.save(args.output / 'olive-rim-before-after.png')
    if args.frame_review:
        for name in ('helmet-material-height-v1.dds', 'mask-material-height-v1.dds'):
            refine_material(args.source / name, args.output / name)


if __name__ == '__main__':
    main()
