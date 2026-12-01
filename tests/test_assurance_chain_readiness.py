"""Real archived-component integration with adversarial synthetic evidence mutations."""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import assurance_chain_readiness as chain
import score_integrity_gate as score
import x402_challenge_gate as x402


def inputs():
    s=json.loads((ROOT/"reports/2026-12-01-live-source-measurement.json").read_text())
    m=json.loads((ROOT/"reports/2026-12-01-synthetic-impact.json").read_text())
    g=score.assess(ROOT/"evidence/gspc-missingness-20261201/after.eval")
    d=ROOT/"evidence/x402-challenge-20261201"
    manifest=json.loads((d/"acquisition.json").read_text())
    c={k:x402.assess(d,k,manifest) for k in ("proof","free-door")}
    return s,m,g,c


class AssuranceChainTests(unittest.TestCase):
    def test_archived_real_components_pass_only_their_own_gates(self):
        receipt=chain.build(*inputs())
        self.assertTrue(chain.verify(receipt))
        r=receipt["readiness"]
        self.assertEqual(r["status"],"HOLD_REQUIRED_ADVANCED_GATES")
        self.assertEqual(r["source_added_cves"],42)
        self.assertEqual(r["source_modified_cves"],76)
        self.assertEqual(r["stale_adapters_n"],5)
        self.assertFalse(r["production_ready"])
        self.assertFalse(r["approved_to_charge"])
        self.assertFalse(r["new_capsule_signed"])
        self.assertEqual(r["stages"]["x402_actual_settlement"],"NOT_ATTEMPTED")

    def test_live_source_tamper_rejected(self):
        s,m,g,c=inputs()
        s["measurement"]["cisa_source_drift"]["added_n"]=99
        with self.assertRaisesRegex(chain.ChainError,"source drift"):
            chain.build(s,m,g,c)

    def test_cross_source_impact_rebinding_rejected(self):
        import threat_source_replay as source
        s,m,g,c=inputs()
        m["impact"]["source_measurement_sha256"]="0"*64
        m["impact_sha256"]=source.digest(source.canonical(m["impact"]))
        with self.assertRaisesRegex(chain.ChainError,"different source"):
            chain.build(s,m,g,c)

    def test_wrong_gspc_denominator_held(self):
        s,m,g,c=inputs()
        g=score.assess(ROOT/"evidence/gspc-missingness-20261201/before.eval")
        with self.assertRaisesRegex(chain.ChainError,"GSPC raw-score"):
            chain.build(s,m,g,c)

    def test_score_gate_cannot_claim_capsule_authority(self):
        s,m,g,c=inputs()
        g["eligible_for_capsule_issuance"]=True
        with self.assertRaisesRegex(chain.ChainError,"capsule signing"):
            chain.build(s,m,g,c)

    def test_x402_payment_promotion_rejected(self):
        s,m,g,c=inputs()
        c["proof"]["payment_settlement"]="PAID"
        with self.assertRaisesRegex(chain.ChainError,"nonpayment"):
            chain.build(s,m,g,c)

    def test_x402_quoted_amount_mutation_rejected(self):
        s,m,g,c=inputs()
        c["free-door"]["requirements"][0]["amount_atomic"]="9000"
        with self.assertRaisesRegex(chain.ChainError,"quotation"):
            chain.build(s,m,g,c)

    def test_rehashed_false_approval_still_rejected(self):
        import threat_source_replay as source
        r=chain.build(*inputs())
        r["readiness"]["production_ready"]=True
        r["readiness_sha256"]=source.digest(source.canonical(r["readiness"]))
        with self.assertRaisesRegex(chain.ChainError,"false readiness"):
            chain.verify(r)

    def test_rehashed_false_charge_still_rejected(self):
        import threat_source_replay as source
        r=chain.build(*inputs())
        r["readiness"]["approved_to_charge"]=True
        r["readiness_sha256"]=source.digest(source.canonical(r["readiness"]))
        with self.assertRaisesRegex(chain.ChainError,"false readiness"):
            chain.verify(r)

    def test_integrity_change_without_rehash_rejected(self):
        r=chain.build(*inputs())
        r["readiness"]["stale_adapters_n"]=0
        with self.assertRaisesRegex(chain.ChainError,"digest mismatch"):
            chain.verify(r)


if __name__=="__main__":
    unittest.main()
