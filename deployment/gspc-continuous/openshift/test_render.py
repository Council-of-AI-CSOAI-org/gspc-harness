import unittest
from render import render
class DeploymentTests(unittest.TestCase):
 def test_candidate_is_suspended_namespace_only(self):
  x=render();self.assertEqual([i["kind"] for i in x["items"]],["ConfigMap","PersistentVolumeClaim","CronJob"])
  s=x["items"][2]["spec"];self.assertIs(s["suspend"],True);self.assertEqual(s["concurrencyPolicy"],"Forbid")
  self.assertEqual(s["schedule"],"*/15 * * * *")
 def test_no_token_or_privilege_and_pin(self):
  pod=render()["items"][2]["spec"]["jobTemplate"]["spec"]["template"]["spec"];c=pod["containers"][0]
  self.assertIs(pod["automountServiceAccountToken"],False)
  self.assertIs(pod["securityContext"]["runAsNonRoot"],True)
  self.assertIn("@sha256:",c["image"]);self.assertIs(c["securityContext"]["readOnlyRootFilesystem"],True)
  self.assertEqual(c["securityContext"]["capabilities"]["drop"],["ALL"])
  self.assertIs(c["securityContext"]["allowPrivilegeEscalation"],False)
 def test_immutable_code_and_deterministic_render(self):
  self.assertEqual(render(),render())
  cm,_,cj=render()["items"];self.assertTrue(cm["immutable"])
  v=cj["spec"]["jobTemplate"]["spec"]["template"]["spec"]["volumes"][0]["configMap"]
  self.assertEqual(cm["metadata"]["name"],v["name"]);self.assertEqual(set(cm["data"]),{x["key"] for x in v["items"]})
if __name__=="__main__":unittest.main()
