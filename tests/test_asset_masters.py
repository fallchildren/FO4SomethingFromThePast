"""Asset-only master dependencies: namespace preservation and inert entry points."""
import copy
import hashlib
import json
import struct
import sys
import unittest
from pathlib import Path
from fo4tools import esprefs, esptree, espwrite as W

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from enable_asset_masters import condition_false, coverage


def ours_only(items):
    result = []
    for it in items:
        if isinstance(it, W.Group):
            it.items = ours_only(it.items)
            if it.items: result.append(it)
        elif it.fid >> 24 not in (2,3): result.append(it)
    return result


class AssetMasterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tree = esptree.load(ROOT / 'Data/fallchildrens_ncr_armor_redux.esp')
        cls.config = json.loads((ROOT / 'config/asset-masters.json').read_text())
        cls.records = {r.fid:r for r in cls.tree.walk()}

    def test_exact_masters_and_all_previous_record_identities_and_bytes(self):
        baseline = json.loads((ROOT / 'tests/fixtures/pre-asset-masters.json').read_text())
        self.assertEqual(self.tree.masters(), baseline['masters'] + self.config['addedMasters'])
        restored = copy.deepcopy(self.tree);restored.items = ours_only(restored.items)
        esprefs.remap_formids(restored, {4:2})
        actual = {f'{r.fid:08X}':hashlib.sha256(r.to_bytes(compress=False)).hexdigest() for r in restored.walk()}
        self.assertEqual(actual, baseline['records'])
        def shape(items):
            return [('G',i.group_type,i.label.hex(),i.stamp,i.version,shape(i.items)) if isinstance(i,W.Group)
                    else ('R',i.sig,f'{i.fid:08X}') for i in items]
        digest = hashlib.sha256(json.dumps(shape(restored.items),separators=(',',':')).encode()).hexdigest()
        self.assertEqual(digest,baseline['treeShapeSha256'])
        self.assertEqual(len(actual),310)
        self.assertTrue(self.tree.header.flags & 0x200)
        self.assertTrue(all((r.fid & 0xFFFFFF) <= 0xFFF for r in self.tree.walk() if r.fid >> 24 == 4))

    def test_all_51_original_recipes_hidden_without_other_payload_changes(self):
        expected = set()
        for spec in self.config['sources'].values():
            for local in spec['suppressedRecipes']:
                fid = (spec['masterIndex'] << 24) | local;expected.add(fid)
                r = copy.deepcopy(self.records[fid])
                self.assertEqual([s.payload for s in r.subs if s.sig == 'CTDA'],[condition_false()])
                r.subs = [s for s in r.subs if s.sig not in ('CTDA','CIS1','CIS2')]
                scratch = esptree.Tree(W.Record('TES4',0,[]),[r])
                esprefs.remap_formids(scratch,{spec['masterIndex']:1})
                self.assertEqual(hashlib.sha256(r.to_bytes(compress=False)).hexdigest(),spec['recipeFingerprints'][f'{local:06X}'])
        self.assertEqual({r.fid for r in self.tree.walk() if r.sig == 'COBJ' and r.fid >> 24 in (2,3)},expected)
        self.assertEqual(len(expected),51)
        # GetIsID's result is Boolean, compared to 2: false regardless of subject.
        self.assertTrue(all(value != 2 for value in (0,1)))

    def test_original_helmet_initially_disabled_not_deleted_and_no_parent_overrides(self):
        ref = self.records[0x030008B2]
        self.assertEqual(ref.sig,'REFR')
        self.assertTrue(ref.flags & 0x800)
        self.assertFalse(ref.flags & 0x20)
        self.assertEqual(ref.get_payload('NAME'),struct.pack('<I',0x030008B1))
        self.assertFalse(any(r.sig in ('WRLD','CELL') for r in self.tree.walk()))
        def path(items, ancestors):
            for it in items:
                if isinstance(it,W.Group):
                    found = path(it.items,ancestors+[(it.group_type,it.label)])
                    if found:return found
                elif it.fid == ref.fid:return ancestors
        ancestors = path(self.tree.items,[])
        self.assertIn((1,struct.pack('<I',0x3C)),ancestors)
        self.assertIn((6,struct.pack('<I',0xE678)),ancestors)
        self.assertEqual({r.fid for r in self.tree.walk() if r.fid >> 24 in (2,3) and r.sig != 'COBJ'},{ref.fid})

    def test_typed_reference_coverage_and_resolution_to_added_masters(self):
        self.assertEqual(coverage(self.tree),self.config['selfReferencesAudited'])
        by_index = {v['masterIndex']:v['forms'] for v in self.config['sources'].values()}
        for r in self.tree.walk():
            for s in r.subs:
                for offset in esprefs.reference_offsets(r.sig,s.sig,s.payload):
                    value = struct.unpack_from('<I',s.payload,offset)[0]
                    if value in (0,0xFFFFFFFF):continue
                    index,local = value >> 24, value & 0xFFFFFF
                    self.assertLessEqual(index,4,(r.sig,s.sig,hex(value)))
                    if index == 4:self.assertIn(value,self.records)
                    elif index in by_index:self.assertIn(f'{local:06X}',by_index[index])


if __name__ == '__main__':unittest.main()
