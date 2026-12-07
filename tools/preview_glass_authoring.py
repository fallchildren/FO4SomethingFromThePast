#!/usr/bin/env python3
"""Offline straight-alpha glass authoring study; NEVER edits installed/source DDS.

Requires Pillow and numpy (developer-only). Produces editable candidate PNGs,
a source-hashed recipe, and a labelled contact sheet. This CPU preview mirrors
our bounded linear-target candidate, not Fallout's exposure/tonemapping, temporal
upscaling, mips, glass optics or motion. Per-layer settings in the draft column
require the matching experimental sceneVisibility.minimumCoverage implementation.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


def linear(rgb):
    return np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)


def encoded(rgb):
    rgb = np.maximum(rgb, 0)
    return np.where(rgb <= .0031308, rgb * 12.92, 1.055 * rgb ** (1 / 2.4) - .055)


def reauthor(image, alpha_strength, colour_gain):
    """Change coverage and linear reflectance independently, keeping straight RGB.

    Alpha curve preserves 0/1 endpoints and spatial ordering. Do not multiply
    RGB by alpha in exported artwork: renderer premultiplies once at the end.
    """
    if alpha_strength <= 0 or colour_gain <= 0:
        raise ValueError('authoring strengths must be positive')
    channels = image.convert('RGBA').split()
    alpha_lut = [round(255 * (1 - (1 - a / 255) ** alpha_strength)) for a in range(256)]
    rgb_lut = np.rint(np.clip(encoded(linear(np.arange(256) / 255) * colour_gain), 0, 1) * 255).astype('uint8').tolist()
    return Image.merge('RGBA', tuple(c.point(rgb_lut) for c in channels[:3]) + (channels[3].point(alpha_lut),))


def composite(image, snapshot, current, opacity, floor):
    # Texture colour is sRGB; alpha is linear coverage, never gamma-decoded.
    pixels = np.asarray(image, dtype=np.float32) / 255
    luminance = snapshot @ np.array([.2126, .7152, .0722], dtype=np.float32)
    # Flat/slowly varying study backgrounds approximate the nine-tap light mean.
    fraction = np.clip((luminance - .001) / .029, 0, 1)
    coverage = floor + (1 - floor) * fraction * fraction * (3 - 2 * fraction)
    colour = linear(pixels[..., :3]) * np.clip(np.sqrt(luminance), .04, 1)[..., None]
    alpha = pixels[..., 3] * opacity * coverage
    delta = colour - snapshot
    budget = snapshot * .25 + .0008
    allowance = np.where(delta >= 0, budget, np.minimum(snapshot, budget))
    limit = (allowance / np.maximum(np.abs(delta), .000001)).min(axis=2)
    alpha = np.minimum(alpha, limit)
    # Both layers reference the SAME pre-contamination snapshot, as the renderer does.
    return colour * alpha[..., None] + current * (1 - alpha[..., None])


def study(data, out):
    data, out = data.resolve(), out.resolve()
    if data == out or data in out.parents:
        raise ValueError('output must be outside canonical Data')
    out.mkdir(parents=True, exist_ok=False)
    size = (640, 360)
    originals, alpha_only, candidates = {}, {}, {}
    recipe = {'status': 'OFFLINE DRAFT ONLY; no automatic runtime installation',
              'colourSpace': 'straight sRGB RGB; linear alpha; exactly one renderer premultiply',
              'previewLimitations': __doc__.split('This CPU preview')[1].strip(), 'layers': {}}
    for name, strength, gain, floor, opacity in [('grime', 4., 3., .75, .7), ('cracks', 1.5, 1.5, .45, .5)]:
        source = data / 'NativeOverlays/ranger-interior' / f'glass-{name}.dds'
        image = Image.open(source).convert('RGBA')
        candidate = reauthor(image, strength, gain)
        candidate_path = out / f'glass-{name}.draft.png'
        candidate.save(candidate_path)
        alpha = np.asarray(image.getchannel('A')) / 255
        visible = alpha > .03
        recipe['layers'][name] = {'source': str(source), 'sourceSha256': hashlib.sha256(source.read_bytes()).hexdigest(),
            'candidateSha256': hashlib.sha256(candidate_path.read_bytes()).hexdigest(),
            'alphaStrength': strength, 'linearColourGain': gain, 'draftCoverageFloor': floor,
            'authoredOpacity': opacity, 'sourceAlphaMedianWhereAbove003': float(np.median(alpha[visible])),
            'sourcePixelFractionAbove003': float(visible.mean())}
        originals[name] = image.resize(size, Image.Resampling.LANCZOS)
        alpha_only[name] = reauthor(image, strength, 1).resize(size, Image.Resampling.LANCZOS)
        candidates[name] = candidate.resize(size, Image.Resampling.LANCZOS)
    sheet = Image.new('RGB', (size[0] * 3, (size[1] + 45) * 3), '#222222')
    draw = ImageDraw.Draw(sheet)
    yy, xx = np.mgrid[:size[1], :size[0]]
    modulation = (.75 + .5 * xx / (size[0] - 1)) * np.where((xx // 80 + yy // 60) % 2, 1.15, .85)
    scenes = [('dark room', [.0015, .0015, .0015]), ('dark outdoors', [.004, .006, .009]), ('brighter view', [.06, .07, .08])]
    columns = [('Current assets/response', originals, False), ('Alpha change ONLY', alpha_only, False), ('DRAFT colour + per-layer coverage', candidates, True)]
    for row, (label, background) in enumerate(scenes):
        snapshot = np.asarray(background, dtype=np.float32) * modulation[..., None]
        for col, (title, images, draft) in enumerate(columns):
            result = snapshot.copy()
            for name in ['grime', 'cracks']:
                settings = recipe['layers'][name]
                result = composite(images[name], snapshot, result, settings['authoredOpacity'], settings['draftCoverageFloor'] if draft else .25)
            pixels = np.rint(np.clip(encoded(result), 0, 1) * 255).astype('uint8')
            x, y = col * size[0], row * (size[1] + 45)
            draw.text((x + 8, y + 5), f'{label} | {title}', fill='white')
            draw.text((x + 8, y + 22), 'CPU study, NOT an in-game screenshot', fill='#aaaaaa')
            sheet.paste(Image.fromarray(pixels), (x, y + 45))
    sheet.save(out / 'contact-sheet.png')
    (out / 'recipe.json').write_text(json.dumps(recipe, indent=2) + '\n')
    print(out / 'contact-sheet.png')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=Path(__file__).resolve().parents[1] / 'Data')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    study(args.data, args.out)
