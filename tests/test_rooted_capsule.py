import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import rooted_capsule as r

class RootedEvidence(unittest.TestCase):
    def setUp(self):
        self.f=r.fixture(Path(__file__).resolve().parents[1]/"evidence/corrections-attestation-20261201/verified_receipt.json")
        self.a=self.f["before"]; self.b=self.f["after"]; self.c=self.f["initial_checkpoint"]; self.d=self.f["next_checkpoint"]
    def test_exact_scope(self):
        self.assertEqual(self.f["metrics"]["held_capsules"],1)
        self.assertEqual(self.f["metrics"]["unaffected_original_capsules"],1)
        self.assertEqual(self.f["metrics"]["verified_independent_receivers"],0)
    def test_valid_extension(self):
        self.assertTrue(r.verify_extension(self.a,self.c,self.b,self.d))
    def test_order_invariant_root(self):
        self.assertEqual(r.merkle(list(self.b)),r.merkle(list(reversed(self.b))))
    def test_changed_node(self):
        b=copy.deepcopy(self.b); b[next(iter(b))]["payload_sha256"]="0"*64
        with self.assertRaises(ValueError): r.validate(b)
    def test_missing_parent(self):
        b=copy.deepcopy(self.b); b.pop(next(iter(self.a)))
        with self.assertRaises(ValueError): r.validate(b)
    def test_rehashed_parent_substitution(self):
        b=copy.deepcopy(self.b); n=next(v for v in b.values() if v["kind"]=="measurement")
        bad=copy.deepcopy(n);bad["parents"]["source"]=bad["parents"]["method"]
        b[r.identifier(bad)]=bad
        with self.assertRaises(ValueError): r.validate(b)
    def test_missing_required_role(self):
        b=copy.deepcopy(self.b); n=next(v for v in b.values() if v["kind"]=="measurement")
        bad=copy.deepcopy(n);bad["parents"].pop("runtime");b[r.identifier(bad)]=bad
        with self.assertRaises(ValueError): r.validate(b)
    def test_wrong_predecessor(self):
        d=dict(self.d,previous_sha256="0"*64)
        self.assertFalse(r.verify_extension(self.a,self.c,self.b,d))
    def test_changed_root(self):
        d=dict(self.d,root="0"*64)
        self.assertFalse(r.verify_extension(self.a,self.c,self.b,d))
    def test_held_state_cannot_disappear(self):
        new=r.checkpoint(self.b,2,r.sha(r.canonical(self.d)));new["held"]=[]
        self.assertFalse(r.verify_extension(self.b,self.d,self.b,new))
    def test_authority_cannot_promote(self):
        d=dict(self.d,authority="PRODUCTION_APPROVED")
        self.assertFalse(r.verify_extension(self.a,self.c,self.b,d))
    def test_checkpoint_count(self):
        d=dict(self.d,node_count=1)
        self.assertFalse(r.verify_extension(self.a,self.c,self.b,d))
    def test_omitted_hold_rejected(self):
        d=dict(self.d,held=[])
        self.assertFalse(r.verify_extension(self.a,self.c,self.b,d))
    def test_supersession_cycle_rejected(self):
        b=copy.deepcopy(self.b)
        n=next(v for v in b.values() if v["kind"]=="supersession")
        i,v=r.node("supersession",b"reverse",{"previous":n["parents"]["replacement"],"replacement":n["parents"]["previous"]})
        b[i]=v
        with self.assertRaises(ValueError): r.validate(b)
    def test_ambiguous_supersession_rejected(self):
        b=copy.deepcopy(self.b)
        n=next(v for v in b.values() if v["kind"]=="supersession")
        i,v=r.node("source",b"another replacement"); b[i]=v
        i,v=r.node("supersession",b"fork",{"previous":n["parents"]["previous"],"replacement":i});b[i]=v
        with self.assertRaises(ValueError): r.validate(b)
    def test_removed_history(self):
        b={i:n for i,n in self.b.items() if n["kind"]!="receiver"}
        self.assertFalse(r.verify_extension(self.a,self.c,b,self.d))
if __name__=="__main__":unittest.main()
