#!/usr/bin/env python3
"""Author original-ESP dependencies and suppress their acquisition paths.

Manual authoring only, with explicitly supplied original plugins. Packaging uses
our canonical ESP and never requires the game or edits a user's source plugins.
"""
import argparse
import copy
import hashlib
import json
import struct
from pathlib import Path
from fo4tools import esprefs, esptree, espwrite as W

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / 'config/asset-masters.json'


def coverage(tree):
    """Independent ambiguity audit, not a scanner used to mutate payloads."""
    own = len(tree.masters()); ids = tree.used_ids(); count = 0
    for r in tree.walk():
        for s in r.subs:
            typed = set(esprefs.reference_offsets(r.sig, s.sig, s.payload))
            for offset in range(len(s.payload) - 3):
                value = struct.unpack_from('<I', s.payload, offset)[0]
                if value >> 24 == own and value in ids:
                    if offset not in typed:
                        raise ValueError(f'Unclassified self-reference candidate: {r.sig} {r.fid:08X} {s.sig} +{offset}')
                    count += 1
    return count


def condition_false():
    # GetIsID(Player base) returns 0 or 1, never 2, for any evaluation subject.
    # No global, quest or player setting is modified to hide these recipes.
    return struct.pack('<B3sfH2sIIIIi', 0, bytes(3), 2., 72, bytes(2), 7, 0, 0, 0, -1)


def relocated(record, index):
    r = copy.deepcopy(record)
    scratch = esptree.Tree(W.Record('TES4', 0, []), [r])
    esprefs.remap_formids(scratch, {1: index})
    return r


def reference_branch(items, target, index):
    """Keep only the existing world/cell child-group path to the reference.

    Master-owned WRLD/CELL records resolve through the group labels. Do not
    copy their entire payloads into our patch and override other world edits.
    """
    result = []
    for it in items:
        if isinstance(it, W.Group):
            children = reference_branch(it.items, target, index)
            if children:
                result.append(W.Group(it.label, it.group_type, it.stamp, it.version, children))
        elif it.fid == target:
            r = relocated(it, index); r.flags |= 0x800  # Initially Disabled, NOT Deleted.
            result.append(r)
    return result


def enable(plugin, redux, enhanced):
    config = json.loads(CONFIG.read_text())
    tree = esptree.load(plugin)
    if tree.masters() != config['previousMasters']:
        raise ValueError('Expected pre-conversion masters; refuse to reapply or renumber an unknown plugin')
    inputs = {}
    for name, path in [('ReduxRanger.esp', redux), ('NVRH Enhanced.esp', enhanced)]:
        spec = config['sources'][name]; raw = Path(path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != spec['sha256']:
            raise ValueError('Original plugin differs from audited input: ' + name)
        source = esptree.parse(raw)
        if source.masters() != ['Fallout4.esm']:
            raise ValueError('Unexpected original master namespace')
        inputs[name] = source
    checked = coverage(tree)
    if checked != config['selfReferencesAudited']:
        raise ValueError('Canonical reference corpus changed; audit before proceeding')
    before = {r.fid: r.to_bytes() for r in tree.walk()}
    esprefs.add_masters(tree, config['addedMasters'])
    # Verify every original record through an inverse typed relocation before
    # adding any compatibility overrides. This preserves local saved identities.
    inverse = copy.deepcopy(tree); esprefs.remap_formids(inverse, {4: 2})
    if before != {r.fid: r.to_bytes() for r in inverse.walk()}:
        raise ValueError('Inverse relocation did not reproduce all original records')
    for name, source in inputs.items():
        spec = config['sources'][name]; index = spec['masterIndex']
        recipes = [r for r in source.walk() if r.sig == 'COBJ']
        if sorted(r.fid & 0xFFFFFF for r in recipes) != spec['suppressedRecipes']:
            raise ValueError('Unexpected source recipe set')
        for original in recipes:
            r = relocated(original, index)
            r.subs = [s for s in r.subs if s.sig not in ('CTDA', 'CIS1', 'CIS2')]
            r.set('CTDA', condition_false()); tree.add_record(r)
    branches = reference_branch(inputs['NVRH Enhanced.esp'].items, 0x010008B2, 3)
    if len(branches) != 1 or branches[0].group_type != 0 or branches[0].label != b'WRLD':
        raise ValueError('Unexpected original placement hierarchy')
    tree._insert_group(branches[0])
    if any(r.sig in ('WRLD','CELL') for r in tree.walk()):
        raise ValueError('Do not introduce broad world/cell overrides')
    tree.write(plugin)
    print(f'Appended two asset masters; relocated {checked} typed self references')
    print('Suppressed 51 original recipes and the original placed helmet; retained all NCR local identities')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plugin', default='Data/fallchildrens_ncr_armor_redux.esp')
    p.add_argument('--redux', required=True)
    p.add_argument('--enhanced', required=True)
    a = p.parse_args(); enable(a.plugin, a.redux, a.enhanced)
