#!/usr/bin/env python3
"""Analyze completed Native Overlays one-shot scene/foreground/alpha captures.

Requires numpy + Pillow. Previews are linear->sRGB references, NOT Fallout's
final tone mapping, exposure, target quantization, colour grading or HUD.
Original DDSs stay intact.
"""
import argparse
import json
import struct
from pathlib import Path
import numpy as np
from PIL import Image


def decode_srgb(x):
    return np.where(x <= .04045, x/12.92, ((np.maximum(x, 0)+.055)/1.055)**2.4)


def encode_srgb(x):
    return np.where(x <= .0031308, x*12.92, 1.055*np.maximum(x, 0)**(1/2.4)-.055)


def unsigned_float(bits, mantissa):
    exponent = (bits >> mantissa) & 31
    fraction = bits & ((1 << mantissa)-1)
    value = np.where(exponent == 0, np.ldexp(fraction.astype(float), -14-mantissa),
                     np.ldexp(1+fraction/(1 << mantissa), exponent.astype(int)-15))
    return np.where(exponent == 31, np.where(fraction == 0, np.inf, np.nan), value)


def read_dds(path):
    blob = Path(path).read_bytes()
    if len(blob) < 148 or blob[:4] != b'DDS ' or blob[84:88] != b'DX10':
        raise ValueError('expected DX10 study DDS')
    height, width = struct.unpack_from('<II', blob, 12)
    fmt, dimension, _, count, _ = struct.unpack_from('<IIIII', blob, 128)
    if dimension != 3 or count != 1 or not 0 < width <= 2048 or not 0 < height <= 2048:
        raise ValueError('unexpected study extent or array')
    bpp = {2:16, 10:8, 24:4, 26:4, 28:4, 29:4, 87:4, 91:4}.get(fmt)
    if bpp is None or len(blob) != 148+height*width*bpp:
        raise ValueError('unsupported format or truncated study payload')
    raw = blob[148:]
    if fmt in (2, 10):
        image = np.frombuffer(raw, dtype='<f4' if fmt == 2 else '<f2').reshape(height,width,4).astype(float)
    elif fmt in (28,29,87,91):
        image = np.frombuffer(raw,dtype=np.uint8).reshape(height,width,4).astype(float)/255
        if fmt in (87,91): image = image[:,:,[2,1,0,3]]
    else:
        packed = np.frombuffer(raw,dtype='<u4').reshape(height,width)
        if fmt == 26:
            image = np.stack([unsigned_float(packed & 2047,6), unsigned_float((packed >> 11)&2047,6),
                              unsigned_float((packed >> 22)&1023,5), np.ones_like(packed)],axis=-1)
        else:
            image = np.stack([(packed&1023)/1023,((packed>>10)&1023)/1023,
                              ((packed>>20)&1023)/1023,(packed>>30)/3],axis=-1)
    return image,fmt


def percentiles(x):
    values = np.asarray(x)[np.isfinite(x)]
    return np.percentile(values,[0,10,50,90,99,100]).tolist() if values.size else None


def analyze(folder, output):
    folder,output = Path(folder).resolve(),Path(output).resolve()
    if output == folder or folder in output.parents or output.exists():
        raise ValueError('use a NEW output folder outside the captured originals')
    if not (folder/'complete.txt').is_file():
        raise ValueError('capture incomplete; do not infer missing data as transparent')
    meta = json.loads((folder/'scene.json').read_text())
    source,fmt = read_dds(folder/'scene.dds')
    # Match the scene SRV: SRGB views decode automatically; non-SRGB encoded
    # views are explicitly decoded by HLSL using the recorded encoding flag.
    background = source[:,:,:3]
    if fmt in (29,91) or not meta['linear']: background = decode_srgb(background)
    output.mkdir(parents=True)
    def preview(name, linear):
        rgb=np.nan_to_num(encode_srgb(linear),nan=0,posinf=1,neginf=0)
        Image.fromarray(np.uint8(np.clip(rgb,0,1)*255)).save(output/(name+'.png'))
    preview('scene-reference',background)
    luma = background @ np.array([.2126,.7152,.0722])
    report={'source':str(folder),'previewWarning':__doc__,'percentileOrder':[0,10,50,90,99,100],
            'scene':meta,'sceneLuminance':percentiles(luma),'nonfiniteSceneValues':int((~np.isfinite(background)).sum()),'layers':[]}
    current=background.copy()
    for path in sorted(folder.glob('layer-*.dds')):
        name=path.stem;info=json.loads((folder/(name+'.json')).read_text())
        q=np.frombuffer((folder/(name+'.constants')).read_bytes(),dtype='<f4')
        if len(q)!=72: raise ValueError('unsupported Quad layout')
        plane,plane_fmt=read_dds(path)
        if plane_fmt!=2 or plane.shape!=source.shape: raise ValueError('plane extent/format mismatch')
        alpha=plane[:,:,3:4]
        if not np.all(np.isfinite(plane)) or np.any(alpha<0) or np.any(alpha>1):
            raise ValueError('invalid shader output; inspect raw capture')
        linear_target=q[12]>.5
        backdrop=current if linear_target else encode_srgb(current)
        composed=plane[:,:,:3]+backdrop*(1-alpha)
        if not linear_target: composed=decode_srgb(composed)
        delta=composed-current
        active=alpha[:,:,0]>.001
        Image.fromarray(np.uint8(np.clip(alpha[:,:,0],0,1)*255)).save(output/(name+'-alpha.png'))
        preview(name+'-composite',composed)
        preview(name+'-absolute-delta-x16',np.abs(delta)*16)
        foreground=np.divide(plane[:,:,:3],alpha,out=np.zeros_like(plane[:,:,:3]),where=alpha>1e-8)
        foreground_linear=foreground if linear_target else decode_srgb(foreground)
        preview(name+'-foreground',foreground_linear)
        report['layers'].append(dict(info,minimumCoverage=float(q[68]-1),authoredOpacity=float(q[11]),
            targetLinear=bool(linear_target),activeFraction=float(active.mean()),alpha=percentiles(alpha),
            activeAlpha=percentiles(alpha[:,:,0][active]),activeAbsoluteDelta=percentiles(np.abs(delta)[active]),
            activeForegroundLuminance=percentiles((foreground_linear @ np.array([.2126,.7152,.0722]))[active])))
        current=composed
    if not report['layers']:raise ValueError('no layer planes captured')
    preview('combined-reference',current)
    (output/'report.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    return report


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('capture',type=Path);parser.add_argument('output',type=Path)
    args=parser.parse_args();print(json.dumps(analyze(args.capture,args.output),indent=2))
