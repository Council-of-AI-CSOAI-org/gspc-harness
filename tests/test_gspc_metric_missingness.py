"""Regression: Inspect 0.3.204 reduces NOANSWER to 0 before custom metrics.

Do not publish a score/denominator for missing or unparsed answers.
"""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tasks"))
from _gspc_scoring import accuracy_measured, usable_n, unmeasured, stderr_gated
from inspect_ai.scorer import NOANSWER, SampleScore, Score


def sample(value, **metadata):
    return SampleScore(score=Score(value=value, metadata=metadata or None))


class GspcMissingnessTests(unittest.TestCase):
    def test_unreduced_noanswer_excluded(self):
        scores = [sample(NOANSWER) for _ in range(24)]
        self.assertTrue(math.isnan(accuracy_measured()(scores)))
        self.assertEqual(usable_n()(scores), 0.0)
        self.assertEqual(unmeasured()(scores), 24.0)

    def test_reduced_noanswer_excluded(self):
        # Actual Inspect 0.3.204 sends score.value=0 rather than 'N' to
        # custom metrics, but retains Score.metadata.
        scores = [sample(0, csoai_unmeasured=True) for _ in range(24)]
        self.assertTrue(math.isnan(accuracy_measured()(scores)))
        self.assertEqual(usable_n()(scores), 0.0)
        self.assertEqual(unmeasured()(scores), 24.0)

    def test_genuine_wrong_answer_is_not_unmeasured(self):
        scores = [sample(0), sample(1), sample(0, csoai_unmeasured=True)]
        self.assertEqual(usable_n()(scores), 2.0)
        self.assertEqual(unmeasured()(scores), 1.0)
        self.assertAlmostEqual(accuracy_measured()(scores), 0.5)

    def test_gated_interval_never_reports_under_floor(self):
        scores = [sample(1) for _ in range(29)]
        self.assertTrue(math.isnan(stderr_gated()(scores)))

    def test_rehashed_missingness_cannot_be_changed_by_value_only(self):
        scores = [sample(0, csoai_unmeasured=True), sample(0)]
        self.assertEqual(usable_n()(scores), 1.0)
        self.assertEqual(unmeasured()(scores), 1.0)


if __name__ == "__main__":
    unittest.main()
