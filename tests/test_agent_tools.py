"""Integration tests for STRUCTURA AI agent tools."""

import json
import unittest

# Import the compatibility shim to expose src/structura.
from harness import EvidenceLedger

from structura.agent_tools import (
    StructuraToolbox,
    build_structura_tools,
)


class StructuraToolDefinitionTests(unittest.TestCase):

    def test_four_core_tools_are_defined(self):
        tools = build_structura_tools()
        names = [item["function"]["name"] for item in tools]

        core_tools = {
            "record_evidence",
            "convert_units",
            "verify_numeric",
            "structura_status",
        }

        self.assertTrue(core_tools.issubset(set(names)))
        self.assertEqual(len(names), 12)
        self.assertEqual(len(names), len(set(names)))

    def test_tool_definitions_have_valid_structure(self):
        for item in build_structura_tools():
            self.assertEqual(item["type"], "function")
            function = item["function"]
            self.assertIn("name", function)
            self.assertIn("description", function)
            self.assertEqual(
                function["parameters"]["type"],
                "object",
            )


class StructuraEvidenceTests(unittest.TestCase):

    def setUp(self):
        self.toolbox = StructuraToolbox()

    def test_record_evidence(self):
        result = json.loads(
            self.toolbox.record_evidence(
                evidence_id="EV-001",
                source_file="structural_report.pdf",
                location="Page 12",
                claim="Beam span is 6 metres",
                value=6,
                unit="m",
            )
        )

        self.assertTrue(result["success"])
        self.assertEqual(result["evidence_id"], "EV-001")
        self.assertEqual(len(self.toolbox.ledger), 1)

    def test_duplicate_evidence_id_is_rejected(self):
        arguments = {
            "evidence_id": "EV-001",
            "source_file": "report.pdf",
            "location": "Page 1",
            "claim": "Test claim",
        }

        self.toolbox.record_evidence(**arguments)

        result = self.toolbox.dispatch(
            "record_evidence",
            arguments,
        )

        parsed = json.loads(result)

        self.assertFalse(parsed["success"])
        self.assertEqual(len(self.toolbox.ledger), 1)

    def test_non_object_metadata_is_rejected(self):
        result = self.toolbox.dispatch(
            "record_evidence",
            {
                "evidence_id": "EV-002",
                "source_file": "report.pdf",
                "location": "Page 2",
                "claim": "Test claim",
                "metadata": "invalid",
            },
        )

        self.assertFalse(json.loads(result)["success"])


class StructuraUnitTests(unittest.TestCase):

    def setUp(self):
        self.toolbox = StructuraToolbox()

    def test_convert_metres_to_millimetres(self):
        result = json.loads(
            self.toolbox.convert_units(
                1,
                "m",
                "mm",
            )
        )

        self.assertTrue(result["success"])
        self.assertAlmostEqual(
            result["converted_value"],
            1000,
        )

    def test_incompatible_units_are_rejected(self):
        result = self.toolbox.dispatch(
            "convert_units",
            {
                "value": 1,
                "source_unit": "m",
                "target_unit": "kg",
            },
        )

        self.assertFalse(json.loads(result)["success"])


class StructuraVerificationTests(unittest.TestCase):

    def setUp(self):
        self.toolbox = StructuraToolbox()

    def test_matching_values_pass(self):
        result = json.loads(
            self.toolbox.verify_numeric(
                expected=5,
                actual=5000,
                unit="m",
                actual_unit="mm",
            )
        )

        self.assertTrue(result["success"])
        self.assertEqual(
            result["verification"]["status"],
            "passed",
        )

    def test_different_values_fail(self):
        result = json.loads(
            self.toolbox.verify_numeric(
                expected=100,
                actual=85,
                unit="kN",
            )
        )

        self.assertTrue(result["success"])
        self.assertEqual(
            result["verification"]["status"],
            "failed",
        )


class StructuraDispatchTests(unittest.TestCase):

    def setUp(self):
        self.toolbox = StructuraToolbox()

    def test_unknown_tool_returns_error(self):
        result = json.loads(
            self.toolbox.dispatch("unknown_tool", {})
        )

        self.assertFalse(result["success"])

    def test_invalid_arguments_return_error(self):
        result = json.loads(
            self.toolbox.dispatch(
                "convert_units",
                {"value": 1},
            )
        )

        self.assertFalse(result["success"])

    def test_status_reports_component_state(self):
        result = json.loads(
            self.toolbox.dispatch("structura_status", {})
        )

        self.assertEqual(result["evidence"]["count"], 0)
        self.assertTrue(result["evidence"]["valid"])
        self.assertEqual(
            result["verification"]["passed"],
            0,
        )
        self.assertEqual(
            result["recovery_history_count"],
            0,
        )

    def test_status_reflects_recorded_evidence(self):
        self.toolbox.record_evidence(
            evidence_id="EV-STATUS",
            source_file="report.pdf",
            location="Page 4",
            claim="Test evidence",
        )

        result = json.loads(self.toolbox.structura_status())

        self.assertEqual(result["evidence"]["count"], 1)


if __name__ == "__main__":
    unittest.main()
