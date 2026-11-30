#!/usr/bin/env python3
"""Restore Enhanced's decal surface/options without replacing Redux geometry.

Authoring only: --enhanced-plugin, --enhanced-ba2 and --redux-ba2 must be
provided explicitly. Packaging uses the checked-in plugin and three finished NIFs.
"""
import argparse
import io
import struct
import tempfile
from pathlib import Path
from fo4tools import ba2, espread, esptree, espwrite as W, nif
from verify_decal_meshes import verify as verify_decal_mesh

OFF = r'Materials\Armor\NVRL\DECALS\DecalHelmetOff.BGSM'


def _relocate_decal_shader(raw, source_texture_set, target_texture_set, material_name):
    # Audited FO4/BS130 layout: shader type, NiObjectNET, flags and UVs,
    # then a typed texture-set reference. Never copy that source index blindly.
    if len(raw) < 44 or struct.unpack_from('<Ii', raw, 8) != (0, -1):
        raise ValueError('Unsupported decal shader extra-data/controller layout')
    if struct.unpack_from('<I', raw, 40)[0] != source_texture_set:
        raise ValueError('Unexpected source decal texture-set reference')
    result = bytearray(raw)
    struct.pack_into('<I', result, 4, material_name)
    struct.pack_into('<I', result, 40, target_texture_set)
    return bytes(result)


def mesh_with_decal(redux_path, original_path, world=False):
    base, original = nif.Nif(redux_path), nif.Nif(original_path)
    blocks = [base.block_data(i) for i in range(len(base.blocks))]
    types = [t for t, _, _ in base.blocks]
    first, count = (10, 3) if world else (23, 5)
    source_first = next(i for i, (t, _, _) in enumerate(original.blocks)
                        if t in {'BSTriShape', 'BSSubIndexTriShape'}
                        and original.str_of(struct.unpack_from('<I', original.block_data(i))[0]).lower() == 'decal')
    if len(blocks) != first or len(original.blocks) != first + count:
        raise ValueError('Unexpected source NIF layout; do not patch a different revision')
    added = [original.block_data(i) for i in range(source_first, source_first + count)]
    imported_types = [t for t, _, _ in original.blocks[source_first:source_first + count]]
    expected_types = (['BSTriShape', 'BSLightingShaderProperty', 'BSShaderTextureSet'] if world else
                      ['BSSubIndexTriShape', 'BSSkin::Instance', 'BSSkin::BoneData',
                       'BSLightingShaderProperty', 'BSShaderTextureSet'])
    if imported_types != expected_types:
        raise ValueError('Unexpected decal block types; do not relocate an unknown graph')
    strings = base.strs + ['Decal' if world else 'DECAL', OFF]
    # The imported surface is rigidly attached to HEAD, with unchanged geometry.
    added[0] = struct.pack('<I', len(base.strs)) + added[0][4:]
    shader = 1 if world else 3
    added[shader] = _relocate_decal_shader(added[shader], source_first + count - 1,
                                         first + count - 1, len(base.strs) + 1)
    if not world:
        # Redux adjusts the skin bind transform. Keep the decal bounds, but use
        # the same HEAD bind transform as Redux's existing rigid visor.
        assert len(added[2]) == len(blocks[20]) == 72
        visor_bone_data = 18 if source_first == 21 else 20
        assert original.block_data(visor_bone_data)[20:] == added[2][20:]
        added[2] = added[2][:20] + blocks[20][20:]
        # Female Enhanced uses a different block ordering; remap its rigid skin
        # and shader references into Redux's ordering instead of copying indices.
        shape = bytearray(added[0]); shape_av, *_ = original.parse_av(source_first)
        struct.pack_into('<ii', shape, shape_av + 16, first + 1, first + 3)
        added[0] = bytes(shape)
        skin = bytearray(added[1])
        struct.pack_into('<I', skin, 4, first + 2)
        struct.pack_into('<I', skin, 12, 12)  # Redux HEAD node (male and female).
        added[1] = bytes(skin)
    av_end, *_ = base.parse_av(0)
    children, = struct.unpack_from('<I', blocks[0], av_end)
    end = av_end + 4 + children * 4
    assert end == len(blocks[0])
    blocks[0] = (blocks[0][:av_end] + struct.pack('<I', children + 1)
                 + blocks[0][av_end + 4:] + struct.pack('<I', first))
    blocks += added
    types += [t for t, _, _ in original.blocks[source_first:source_first + count]]
    raw = Path(redux_path).read_bytes()
    stream = io.BytesIO(raw)
    stream.readline(); stream.seek(9, 1)
    count_offset = stream.tell(); stream.read(8)
    for _ in range(4): stream.read(stream.read(1)[0])
    prefix = bytearray(raw[:stream.tell()])
    struct.pack_into('<I', prefix, count_offset, len(blocks))
    unique_types = list(dict.fromkeys(types))
    out = prefix + struct.pack('<H', len(unique_types))
    for name in unique_types:
        encoded = name.encode('ascii'); out += struct.pack('<I', len(encoded)) + encoded
    out += struct.pack('<%dH' % len(types), *(unique_types.index(t) for t in types))
    out += struct.pack('<%dI' % len(blocks), *(len(b) for b in blocks))
    out += struct.pack('<II', len(strings), max(len(s) for s in strings))
    for name in strings:
        encoded = name.encode('latin1'); out += struct.pack('<I', len(encoded)) + encoded
    out += struct.pack('<I', 0)  # No stream groups in these source NIFs.
    out += b''.join(blocks)
    _, offset, size = base.blocks[-1]
    out += raw[offset + size:]  # Original root/footer.
    base.f.close(); original.f.close()
    return bytes(out)


def restore(plugin, enhanced_plugin, enhanced_ba2, redux_ba2, data):
    tree = esptree.load(plugin)
    _, original = espread.load(enhanced_plugin)
    wanted = [r for r in original if r.edid and (
        r.edid in {'kywd_ap_DecalHelmet', 'kywd_ma_DecalHelmet'} or
        r.edid.startswith(('mswp_Decal_', 'omod_NVRHDecal_', 'co_NVRHDecal_')))]
    assert len(wanted) == 41
    remap = {r.fid: (len(tree.masters()) << 24) | (r.fid & 0xFFFFFF) for r in wanted}
    existing = tree.used_ids()
    if existing & set(remap.values()):
        raise ValueError('Decal IDs already occupied; review rather than overwrite')
    for old in wanted:
        subs = []
        for key, raw in old.subrecords():
            value = bytearray(raw)
            if key in {'CNAM', 'MNAM'} and len(value) == 4:
                fid, = struct.unpack('<I', value)
                if fid in remap: struct.pack_into('<I', value, 0, remap[fid])
            if old.type == 'OMOD' and key == 'DATA':
                # FO4 OMOD DATA's attach point is at byte 16; its FormID
                # material-swap property is at byte 40 in these source records.
                for offset in (16, 40):
                    fid, = struct.unpack_from('<I', value, offset)
                    if fid in remap: struct.pack_into('<I', value, offset, remap[fid])
            subs.append((key, bytes(value)))
        tree.add_record(W.Record(old.type, remap[old.fid], subs, form_version=131))
    helmet = tree.find('ARMO', (len(tree.masters()) << 24) | 0x8B1)
    addon = tree.find('ARMA', (len(tree.masters()) << 24) | 0x800)
    assert helmet is not None and addon is not None
    # Make the decal attachment visible at the armor workbench and match it to
    # this helmet; keep all existing color/light/TNV attachment points intact.
    for key, extra in [('KWDA', remap[0x01000845]), ('APPR', remap[0x01000844])]:
        sub = next(s for s in helmet.subs if s.sig == key)
        sub.payload += struct.pack('<I', extra)
    kw = next(s for s in helmet.subs if s.sig == 'KWDA')
    helmet.set('KSIZ', struct.pack('<I', len(kw.payload) // 4))
    helmet.set('MOD2', b'fcNCR\\ReduxHelmetDecalsGO.nif\0')
    addon.set('MOD2', b'fcNCR\\ReduxHelmetDecals.nif\0')
    addon.set('MOD3', b'fcNCR\\ReduxHelmetDecalsF.nif\0')
    with tempfile.TemporaryDirectory() as tmp:
        # Keep the original male/female decal geometry and Redux's corresponding
        # bind transforms; never use the male surface as a female substitute.
        for suffix in ('', 'F', 'GO'):
            source_suffix = suffix
            source = f'meshes/Armor/NVRL/RangerHelmetLight{source_suffix}.nif'
            target = f'meshes/Erynture/ReduxRanger/ReduxHelmet{suffix}.nif'
            ba2.extract_file(enhanced_ba2, source, tmp)
            ba2.extract_file(redux_ba2, target, tmp)
            result = mesh_with_decal(Path(tmp) / target, Path(tmp) / source, suffix == 'GO')
            dest = Path(data) / 'Meshes/fcNCR' / f'ReduxHelmetDecals{suffix}.nif'
            dest.parent.mkdir(parents=True, exist_ok=True); dest.write_bytes(result)
            check = nif.Nif(dest)
            assert check.strs[-1] == OFF
            check.f.close()
            verify_decal_mesh(dest)
    tree.write(plugin)
    print('Restored 13 decal options, 41 records and three Redux-preserving meshes')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plugin', default='Data/fallchildrens_ncr_armor_redux.esp')
    p.add_argument('--data', default='Data')
    p.add_argument('--enhanced-plugin', required=True)
    p.add_argument('--enhanced-ba2', required=True)
    p.add_argument('--redux-ba2', required=True)
    a = p.parse_args()
    restore(a.plugin, a.enhanced_plugin, a.enhanced_ba2, a.redux_ba2, a.data)
