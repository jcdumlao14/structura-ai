"""Tests for independent engineering verification."""

import unittest

from harness import EvidenceLedger, EvidenceRecord
from structura.verifier import EngineeringVerifier


class EngineeringVerifierTests(unittest.TestCase):

    def test_equal_values_pass(self):
        verifier = EngineeringVerifier()
        result = verifier.check_numeric(5, 5, "m")
        self.assertEqual(result.status, "passed")

    def test_equivalent_units_pass(self):
        verifier = EngineeringVerifier()
        result = verifier.check_numeric(5, 5000, "m", actual_unit="mm")
        self.assertTrue(result.passed)
        self.assertAlmostEqual(result.actual, 5)

    def test_difference_beyond_tolerance_fails(self):
        verifier = EngineeringVerifier()
        result = verifier.check_numeric(100, 85, "kN")
        self.assertEqual(result.status, "failed")

    def test_small_difference_within_tolerance_passes(self):
        verifier = EngineeringVerifier()
        result = verifier.check_numeric(
            100, 100.00001, "kN",
            absolute_tolerance=0.001,
            relative_tolerance=0,
        )
        self.assertTrue(result.passed)

    def test_incompatible_units_require_review(self):
        verifier = EngineeringVerifier()
        result = verifier.check_numeric(5, 5, "m", actual_unit="kN")
        self.assertEqual(result.status, "review_required")

    def test_negative_tolerance_requires_review(self):
        verifier = EngineeringVerifier()
        result = verifier.check_numeric(
            5, 5, "m", absolute_tolerance=-1
        )
        self.assertEqual(result.status, "review_required")

    def test_non_finite_value_requires_review(self):
        verifier = EngineeringVerifier()
        result = verifier.check_numeric(float("nan"), 5, "m")
        self.assertEqual(result.status, "review_required")

    def test_boolean_value_requires_review(self):
        verifier = EngineeringVerifier()
        result = verifier.check_numeric(True, 1, "m")
        self.assertEqual(result.status, "review_required")

    def test_range_check_passes(self):
        verifier = EngineeringVerifier()
        result = verifier.check_range(5, 0, 10, "m")
        self.assertTrue(result.passed)

    def test_range_check_converts_units(self):
        verifier = EngineeringVerifier()
        result = verifier.check_range(
            5000, 0, 10, "m", value_unit="mm"
        )
        self.assertTrue(result.passed)
        self.assertAlmostEqual(result.actual, 5)

    def test_range_check_fails_outside_range(self):
        verifier = EngineeringVerifier()
        result = verifier.check_range(12, 0, 10, "m")
        self.assertEqual(result.status, "failed")

    def test_invalid_range_requires_review(self):
        verifier = EngineeringVerifier()
        result = verifier.check_range(5, 10, 0, "m")
        self.assertEqual(result.status, "review_required")

    def test_evidence_status_updated(self):
        ledger = EvidenceLedger()
        ledger.add(EvidenceRecord(
            "E100", "design.pdf", "Page 2", "Beam length", 5, "m"
        ))

        verifier = EngineeringVerifier(ledger)
        verifier.check_numeric(
            5, 5, "m", evidence_id="E100"
        )

        self.assertEqual(
            ledger.get("E100").verification_status, "passed"
        )

    def test_failed_check_updates_evidence(self):
        ledger = EvidenceLedger()
        ledger.add(EvidenceRecord(
            "E101", "design.pdf", "Page 3", "Column load", 100, "kN"
        ))

        verifier = EngineeringVerifier(ledger)
        verifier.check_numeric(
            100, 80, "kN", evidence_id="E101"
        )

        self.assertEqual(
            ledger.get("E101").verification_status, "failed"
        )

    def test_summary_counts_results(self):
        verifier = EngineeringVerifier()
        verifier.check_numeric(5, 5, "m")
        verifier.check_numeric(5, 4, "m")
        verifier.check_numeric(5, 5, "m", actual_unit="kN")

        self.assertEqual(
            verifier.summary(),
            {"passed": 1, "failed": 1, "review_required": 1},
        )

    def test_export_results(self):
        verifier = EngineeringVerifier()
        verifier.check_numeric(5, 5, "m")

        exported = verifier.export_results()
        self.assertEqual(len(exported), 1)
        self.assertEqual(exported[0]["status"], "passed")


if __name__ == "__main__":
    unittest.main()
