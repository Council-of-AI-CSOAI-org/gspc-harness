import copy,json,tempfile,unittest
from pathlib import Path
from verify_candidate import create,verify_run
HERE=Path(__file__).resolve().parent
A=HERE/"evidence/run-a.json";B=HERE/"evidence/run-b.json"
class CandidateTests(unittest.TestCase):
 def test_real_replay_and_growth(self):
  r=create([A,B]);self.assertEqual(r["label_agreement"],24)
  self.assertEqual(r["initial_checkpoint"]["node_count"],6)
  self.assertEqual(r["next_checkpoint"]["node_count"],8)
  self.assertEqual(r["release_state"],"HOLD_FOR_REVIEW")
 def mutate(self,fn):
  d=json.loads(A.read_text());fn(d)
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/"bad.json";p.write_text(json.dumps(d))
   with self.assertRaises(ValueError):verify_run(p)
 def test_fake_accuracy(self):self.mutate(lambda d:d["legacy"].update(accuracy_measured=1))
 def test_wrong_expected(self):self.mutate(lambda d:d["rows"][0].update(expected="LIMITED_RISK"))
 def test_raw_label_change(self):self.mutate(lambda d:d["rows"][0].update(raw_output="PROHIBITED"))
 def test_omitted_row(self):self.mutate(lambda d:d["rows"].pop())
 def test_unapproved_release(self):self.mutate(lambda d:d.update(production_release_authority=True))
 def test_interval_below_floor(self):self.mutate(lambda d:d["strict"].update(interval=[0.1,0.9]))
 def test_duplicate_run(self):
  with self.assertRaises(ValueError):create([A,A])
if __name__=="__main__":unittest.main()
