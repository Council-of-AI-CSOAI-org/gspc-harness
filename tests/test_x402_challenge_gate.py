"""Actual archived x402 402 challenges + isolated semantic tamper fixtures.

No wallet, settlement, payment verification or network requests in these tests.
"""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import x402_challenge_gate as gate
DIR = ROOT / "evidence" / "x402-challenge-20261201"


def payload(stem):
    h = json.loads((DIR / (stem + ".header.json")).read_text())
    b = json.loads((DIR / (stem + ".body.json")).read_text())
    return h, b


class ChallengeParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((DIR / "acquisition.json").read_text())

    def test_real_paid_quote_parity(self):
        actual = gate.assess(DIR, "proof", self.manifest)
        self.assertEqual(actual["status"], "PASS_CHALLENGE_PARITY")
        self.assertEqual(actual["requirements"][0]["amount_atomic"], "20000")
        self.assertFalse(actual["paid_customer_claim"])
        self.assertEqual(actual["capsule_issuer_signature"], "NOT_VERIFIED")
        self.assertEqual(actual["payment_settlement"], "NOT_ATTEMPTED")

    def test_real_zero_quote_parity_is_not_payment(self):
        actual = gate.assess(DIR, "free-door", self.manifest)
        self.assertEqual(actual["status"], "PASS_CHALLENGE_PARITY")
        self.assertEqual(actual["requirements"][0]["amount_atomic"], "0")
        self.assertEqual(actual["recipient_acknowledgement"], "NOT_OBSERVED")

    def test_extra_body_product_metadata_is_allowed(self):
        h, b = payload("proof")
        self.assertNotIn("csoai_pricing", h["accepts"][0])
        self.assertIn("csoai_pricing", b["accepts"][0])
        self.assertEqual(gate.check(h, b, 402)["status"], "PASS_CHALLENGE_PARITY")

    def test_header_amount_mutation_refused(self):
        h, b = payload("proof")
        h["accepts"][0]["amount"] = "50000"
        with self.assertRaisesRegex(gate.ChallengeError, "payment requirement"):
            gate.check(h, b, 402)

    def test_body_amount_mutation_refused(self):
        h, b = payload("proof")
        b["accepts"][0]["amount"] = "50000"
        with self.assertRaises(gate.ChallengeError):
            gate.check(h, b, 402)

    def test_product_quote_mutation_refused(self):
        h, b = payload("proof")
        b["accepts"][0]["csoai_pricing"]["offered_amount_atomic"] = "123456"
        with self.assertRaisesRegex(gate.ChallengeError, "offered product price"):
            gate.check(h, b, 402)

    def test_network_mutation_refused(self):
        h, b = payload("proof")
        b["accepts"][0]["network"] = "eip155:1"
        with self.assertRaises(gate.ChallengeError):
            gate.check(h, b, 402)

    def test_resource_mutation_refused(self):
        h, b = payload("proof")
        b["resource"]["url"] = "https://unrelated.example/path"
        with self.assertRaisesRegex(gate.ChallengeError, "resource"):
            gate.check(h, b, 402)

    def test_offer_receipt_info_mutation_refused(self):
        h, b = payload("proof")
        b["extensions"]["offer-receipt"]["info"]["changed"] = True
        with self.assertRaisesRegex(gate.ChallengeError, "offer-receipt"):
            gate.check(h, b, 402)

    def test_bazaar_mutation_refused(self):
        h, b = payload("proof")
        b["extensions"]["bazaar"] = {"info": "changed"}
        with self.assertRaisesRegex(gate.ChallengeError, "bazaar"):
            gate.check(h, b, 402)

    def test_non_402_refused(self):
        h, b = payload("proof")
        with self.assertRaisesRegex(gate.ChallengeError, "402"):
            gate.check(h, b, 200)

    def test_manifest_tamper_refused(self):
        m = copy.deepcopy(self.manifest)
        m["observations"][0]["header_sha256"] = "f" * 64
        with self.assertRaisesRegex(gate.ChallengeError, "SHA-256 mismatch"):
            gate.assess(DIR, "proof", m)

    def test_claims_never_auto_upgrade(self):
        h, b = payload("free-door")
        x = gate.check(h, b, 402)
        for name in ("payment_settlement", "delivered_artifact",
                     "recipient_acknowledgement", "independent_verification"):
            self.assertIn("NOT_", x[name])


if __name__ == "__main__":
    unittest.main()
