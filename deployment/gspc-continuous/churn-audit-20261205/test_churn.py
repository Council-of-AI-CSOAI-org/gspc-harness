import unittest,copy,tempfile,json,pathlib
import churn_audit as a
ROOT=pathlib.Path(__file__).resolve().parent
class TestChurn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old=a.snap(ROOT,a.REVS[1]);cls.new=a.snap(ROOT,a.REVS[2])
    def test_real_transition(self):
        r=a.transition(self.old,self.new)
        self.assertEqual((r["new_discoveries"],r["new_probe_identities"],r["unchanged_discoveries"]),(30,30,14062))
        self.assertEqual(sum(x["state"]=="CHANGED" for x in r["surfaces"]),4)
    def test_prefix_rewrite(self):
        n=copy.deepcopy(self.new);n["files"]["queue.jsonl"]=b" "+n["files"]["queue.jsonl"]
        with self.assertRaisesRegex(ValueError,"FROZEN_PREFIX_CHANGED"):a.transition(self.old,n)
    def test_historical_discovery_removal(self):
        n=copy.deepcopy(self.new);n["ids"].pop(next(iter(self.old["ids"])))
        with self.assertRaisesRegex(ValueError,"DISCOVERY_REMOVED"):a.transition(self.old,n)
    def test_historical_discovery_mutation(self):
        n=copy.deepcopy(self.new);n["ids"][next(iter(self.old["ids"]))]["as_of"]="changed"
        with self.assertRaisesRegex(ValueError,"DISCOVERY_MUTATED"):a.transition(self.old,n)
    def test_probe_removal(self):
        n=copy.deepcopy(self.new);n["probes"].remove(next(iter(self.old["probes"])))
        with self.assertRaisesRegex(ValueError,"PROBE_HISTORY_REMOVED"):a.transition(self.old,n)
    def test_status_hash_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/a.REVS[2];p.mkdir()
            for k,v in self.new["files"].items():(p/k).write_bytes(v+(b" " if k=="queue.jsonl" else b""))
            with self.assertRaisesRegex(ValueError,"INPUT_HASH"):a.snap(pathlib.Path(d),a.REVS[2])
    def test_duplicate_and_nonfinite(self):
        for b in (b'{"a":1,"a":2}',b'{"a":NaN}'):
            with self.assertRaises(ValueError):a.strict_json(b)
if __name__=="__main__":unittest.main()
