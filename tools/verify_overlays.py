#!/usr/bin/env python3
"""Verify NCR's frozen loose overlay payload and separate framework resources."""
import hashlib
import json
import posixpath
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'config/overlay-assets.json'
FRAMEWORK = ROOT / 'third_party/native-overlays/Data'
NV_SOURCES = 'F4SE/Plugins/NativeOverlays/nightvision_sources.txt'
ENVIRONMENT = 'F4SE/Plugins/NativeOverlays/steel-environment.dds'


def verify(data, manifest_path=MANIFEST, framework=FRAMEWORK):
    data = Path(data)
    manifest = json.loads(Path(manifest_path).read_text())
    files = manifest['files']
    external = manifest['frameworkResources']
    if manifest['schema'] != 1 or set(files) & set(external):
        raise ValueError('Invalid overlay asset manifest')
    for name, expected in {**files, **external}.items():
        path = PurePosixPath(name)
        if path.is_absolute() or '..' in path.parts or '\\' in name:
            raise ValueError('Invalid payload path: ' + name)
        source = (data if name in files else Path(framework)) / name
        content = source.read_bytes()
        if len(content) != expected['bytes'] or hashlib.sha256(content).hexdigest() != expected['sha256']:
            raise ValueError('Manifest asset changed: ' + name)
        if name in external and (data / name).exists():
            raise ValueError('Framework runtime resource must not be bundled: ' + name)
    actual = {p.relative_to(data).as_posix() for base in ('NativeOverlays', 'F4SE')
              if (data / base).exists() for p in (data / base).rglob('*') if p.is_file()}
    if actual != set(files):
        raise ValueError('Unexpected/missing loose payload: ' + repr(actual ^ set(files)))
    definition = json.loads((data / manifest['definition']).read_text())
    referenced = set()
    for layer in definition['layers']:
        for mapping, keys in ((layer, ('texture', 'normalMap', 'materialMap')),
                              (layer.get('blood', {}), ('flowMap', 'flowMask')),
                              (layer.get('glass', {}), ('dropletsMap', 'rivuletsMap'))):
            for key in keys:
                if mapping.get(key):
                    name = posixpath.normpath(str(PurePosixPath(manifest['definition']).parent / mapping[key]))
                    if name not in files and name not in external:
                        raise ValueError('Unshipped/unprovided overlay resource: ' + name)
                    referenced.add(name)
    if referenced != (set(files) - {manifest['definition'], NV_SOURCES, ENVIRONMENT}) | set(external):
        raise ValueError('Unused or missing declared artwork')
    print(f'Verified {len(files)} loose NCR files; {len(external)} resources supplied by NativeOverlays')
    return manifest


if __name__ == '__main__':
    verify(sys.argv[1] if len(sys.argv) > 1 else ROOT / 'Data')
