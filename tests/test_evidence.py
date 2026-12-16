import json
import tempfile
import unittest
from pathlib import Path

from harness import EvidenceLedger, EvidenceRecord
from structura.evidence import VALID_STATUSES


class EvidenceLedgerTests(unittest.TestCase):

    def test_add_and_retrieve(self):
        ledger = EvidenceLedger()
        record = EvidenceRecord(
            "E001", "design.pdf", "Page 4",
            "Beam length", 5.0, "m"
        )
        ledger.add(record)
        self.assertEqual(ledger.get("E001").value, 5.0)
        self.assertEqual(ledger.validate(), [])

    def test_duplicate_evidence_rejected(self):
        ledger = EvidenceLedger()
        record = EvidenceRecord(
            "E001", "design.pdf", "Page 1", "Load"
        )
        ledger.add(record)
        with self.assertRaises(ValueError):
            ledger.add(record)

    def test_empty_evidence_id_rejected(self):
        ledger = EvidenceLedger()
        with self.assertRaises(ValueError):
            ledger.add(EvidenceRecord("", "design.pdf", "Page 1", "Load"))

    def test_missing_source_file_rejected(self):
        ledger = EvidenceLedger()
        with self.assertRaises(ValueError):
            ledger.add(EvidenceRecord("E001", " ", "Page 1", "Load"))

    def test_missing_source_location_detected(self):
        ledger = EvidenceLedger()
        ledger.add(EvidenceRecord("E002", "design.pdf", "", "Load"))
        self.assertTrue(any("missing source location" in e for e in ledger.validate()))

    def test_missing_claim_detected(self):
        ledger = EvidenceLedger()
        ledger.add(EvidenceRecord("E003", "design.pdf", "Page 2", " "))
        self.assertTrue(any("missing claim" in e for e in ledger.validate()))

    def test_new_records_are_unverified_by_default(self):
        record = EvidenceRecord(
            "E004", "design.pdf", "Page 3", "Column load", 25, "kN"
        )
        self.assertEqual(record.verification_status, "unverified")
        self.assertIn(record.verification_status, VALID_STATUSES)

    def test_export_and_json_round_trip(self):
        ledger = EvidenceLedger()
        ledger.add(EvidenceRecord(
            "E005",
            "design.pdf",
            "Page 8, Table 2",
            "Column load",
            25,
            "kN",
            calculation_method="Extracted from source table",
            metadata={"discipline": "structural"},
        ))

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "nested" / "evidence.json"
            ledger.export(output)

            self.assertTrue(output.is_file())
            payload = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(len(payload), 1)
            self.assertEqual(payload[0]["evidence_id"], "E005")
            self.assertEqual(payload[0]["unit"], "kN")
            self.assertEqual(payload[0]["verification_status"], "unverified")
            self.assertEqual(payload[0]["metadata"]["discipline"], "structural")

    def test_invalid_ledger_cannot_be_exported(self):
        ledger = EvidenceLedger()
        ledger.add(EvidenceRecord("E006", "design.pdf", "", "Load"))

        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "evidence.json"
            with self.assertRaises(ValueError):
                ledger.export(output)
            self.assertFalse(output.exists())

    def test_non_json_value_is_rejected_during_export(self):
        ledger = EvidenceLedger()
        ledger.add(EvidenceRecord(
            "E007", "design.pdf", "Page 1", "Unsupported value", object()
        ))

        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                ledger.export(Path(tmp) / "evidence.json")


    def test_non_finite_numbers_are_rejected_during_validation_and_export(self):
        invalid_cases = [
            ("nan", float("nan"), {}),
            ("positive_infinity", float("inf"), {}),
            ("negative_infinity", float("-inf"), {}),
            ("nested_metadata", 25.0, {"calculation": {"result": float("nan")}}),
        ]

        with tempfile.TemporaryDirectory() as tmp:
            for label, value, metadata in invalid_cases:
                with self.subTest(case=label):
                    ledger = EvidenceLedger()
                    ledger.add(EvidenceRecord(
                        f"NONFINITE_{label}",
                        "design.pdf",
                        "Page 1",
                        "Non-finite numeric value",
                        value,
                        metadata=metadata,
                    ))

                    errors = ledger.validate()

                    self.assertTrue(
                        any("non-JSON-serializable data" in error for error in errors),
                        f"Expected validation to reject {label}",
                    )

                    output = Path(tmp) / f"{label}.json"

                    with self.assertRaises(ValueError):
                        ledger.export(output)

                    self.assertFalse(
                        output.exists(),
                        f"Invalid evidence was unexpectedly exported: {label}",
                    )



if __name__ == "__main__":
    unittest.main()
