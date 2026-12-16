"""Tests for the STRUCTURA AI Completion Gate."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from harness import EvidenceLedger, EvidenceRecord
from structura.completion import CompletionGate


class CompletionGateTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.workdir = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def make_file(self, relative_path, content="deliverable"):
        path = self.workdir / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def test_complete_when_all_checks_pass(self):
        self.make_file("report.txt")
        ledger = EvidenceLedger()
        gate = CompletionGate(self.workdir, ["report.txt"])

        report = gate.assess(ledger=ledger)

        self.assertEqual(report.status, "complete")
        self.assertTrue(report.complete)
        self.assertEqual(report.checked_deliverables, ("report.txt",))
        self.assertEqual(report.issues, ())

    def test_missing_deliverable_is_incomplete(self):
        gate = CompletionGate(self.workdir, ["missing.pdf"])

        report = gate.assess()

        self.assertEqual(report.status, "incomplete")
        self.assertFalse(report.complete)
        self.assertIn("Missing deliverable: missing.pdf", report.issues)

    def test_empty_deliverable_is_incomplete(self):
        self.make_file("empty.txt", "")
        gate = CompletionGate(self.workdir, ["empty.txt"])

        report = gate.assess()

        self.assertEqual(report.status, "incomplete")
        self.assertIn("Empty deliverable: empty.txt", report.issues)

    def test_absolute_path_is_rejected(self):
        gate = CompletionGate(self.workdir, [str(self.workdir / "report.txt")])

        report = gate.assess()

        self.assertEqual(report.status, "incomplete")
        self.assertTrue(any("absolute path" in issue for issue in report.issues))

    def test_parent_traversal_is_rejected(self):
        gate = CompletionGate(self.workdir, ["../outside.txt"])

        report = gate.assess()

        self.assertEqual(report.status, "incomplete")
        self.assertTrue(any("outside workdir" in issue for issue in report.issues))

    def test_invalid_evidence_requires_review(self):
        self.make_file("report.txt")
        ledger = EvidenceLedger()
        ledger.add(EvidenceRecord(
            evidence_id="E-001",
            source_file="input.pdf",
            location="page 1",
            claim="",
        ))
        gate = CompletionGate(self.workdir, ["report.txt"])

        report = gate.assess(ledger=ledger)

        self.assertEqual(report.status, "review_required")
        self.assertTrue(any("Evidence validation:" in issue for issue in report.issues))

    def test_failed_verification_requires_review(self):
        self.make_file("report.txt")
        gate = CompletionGate(self.workdir, ["report.txt"])
        results = [
            SimpleNamespace(status="failed", check_id="beam-deflection")
        ]

        report = gate.assess(verification_results=results)

        self.assertEqual(report.status, "review_required")
        self.assertIn("Verification failed: beam-deflection", report.issues)

    def test_unknown_verification_status_requires_review(self):
        self.make_file("report.txt")
        gate = CompletionGate(self.workdir, ["report.txt"])
        results = [{"status": "unknown", "check_id": "check-unknown"}]

        report = gate.assess(verification_results=results)

        self.assertEqual(report.status, "review_required")

    def test_recovery_escalation_requires_review(self):
        self.make_file("report.txt")
        gate = CompletionGate(self.workdir, ["report.txt"])
        history = [{
            "operation_id": "file-inspection",
            "action": "escalate",
            "requires_review": True,
        }]

        report = gate.assess(recovery_history=history)

        self.assertEqual(report.status, "review_required")
        self.assertIn(
            "Recovery requires review: file-inspection", report.issues
        )

    def test_recovered_retry_does_not_require_review(self):
        self.make_file("report.txt")
        gate = CompletionGate(self.workdir, ["report.txt"])
        history = [{
            "operation_id": "network-call",
            "action": "retry",
            "requires_review": False,
        }]

        report = gate.assess(recovery_history=history)

        self.assertEqual(report.status, "complete")

    def test_missing_deliverable_takes_priority(self):
        gate = CompletionGate(self.workdir, ["missing.pdf"])
        results = [
            SimpleNamespace(status="failed", check_id="calculation")
        ]

        report = gate.assess(verification_results=results)

        self.assertEqual(report.status, "incomplete")
        self.assertTrue(any("Verification failed" in issue for issue in report.issues))

    def test_report_can_be_converted_to_dict(self):
        self.make_file("report.txt")
        gate = CompletionGate(self.workdir, ["report.txt"])

        report = gate.assess()
        result = report.to_dict()

        self.assertEqual(result["status"], "complete")
        self.assertTrue(result["complete"])
        self.assertEqual(result["checked_deliverables"], ("report.txt",))


if __name__ == "__main__":
    unittest.main()
