"""Agent-level integration tests for STRUCTURA deterministic tools."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import serve


class MockPLESession:
    """Minimal evaluator session for testing Agent.run_tool."""

    def __init__(self):
        self.workdir = "/task"
        self.logs = []

    async def log(self, message):
        self.logs.append(message)


class StructuraAgentToolIntegrationTests(
    unittest.IsolatedAsyncioTestCase
):
    def create_agent(self):
        session = MockPLESession()
        return serve.Agent(session), session

    async def call_tool(self, agent, name, arguments):
        output = await agent.run_tool(name, arguments)
        try:
            return json.loads(output)
        except (TypeError, json.JSONDecodeError):
            self.fail(f"Expected JSON output from {name}, received: {output}")

    def test_all_four_structura_tools_are_registered(self):
        agent, _ = self.create_agent()

        names = {
            item.get("function", {}).get("name")
            for item in agent.tools
        }

        expected = {
            "record_evidence",
            "convert_units",
            "verify_numeric",
            "structura_status",
        }

        self.assertTrue(expected.issubset(names))

    async def test_record_evidence_through_agent(self):
        agent, session = self.create_agent()

        result = await self.call_tool(
            agent,
            "record_evidence",
            {
                "evidence_id": "EV-001",
                "source_file": "structural_report.pdf",
                "location": "Page 12",
                "claim": "Beam span is 6 metres",
                "value": 6,
                "unit": "m",
            },
        )

        self.assertTrue(result["success"])
        self.assertEqual(result["evidence_id"], "EV-001")
        self.assertEqual(result["verification_status"], "unverified")
        self.assertTrue(session.logs)

    async def test_recorded_evidence_appears_in_agent_status(self):
        agent, _ = self.create_agent()

        await self.call_tool(
            agent,
            "record_evidence",
            {
                "evidence_id": "EV-002",
                "source_file": "design.xlsx",
                "location": "Sheet1!B4",
                "claim": "Column height is 3 metres",
                "value": 3,
                "unit": "m",
            },
        )

        status = await self.call_tool(
            agent,
            "structura_status",
            {},
        )

        self.assertEqual(status["evidence"]["count"], 1)
        self.assertTrue(status["evidence"]["valid"])

    async def test_unit_conversion_through_agent(self):
        agent, _ = self.create_agent()

        result = await self.call_tool(
            agent,
            "convert_units",
            {
                "value": 2.5,
                "source_unit": "m",
                "target_unit": "mm",
            },
        )

        self.assertTrue(result["success"])
        self.assertAlmostEqual(
            result["converted_value"],
            2500.0,
        )
        self.assertEqual(result["target_unit"], "mm")

    async def test_passing_numeric_verification_through_agent(self):
        agent, _ = self.create_agent()

        result = await self.call_tool(
            agent,
            "verify_numeric",
            {
                "expected": 100,
                "actual": 100,
                "unit": "kN",
                "check_id": "CHECK-PASS",
            },
        )

        self.assertTrue(result["success"])
        self.assertEqual(
            result["verification"]["status"],
            "passed",
        )

    async def test_failed_numeric_verification_is_not_a_pass(self):
        agent, _ = self.create_agent()

        result = await self.call_tool(
            agent,
            "verify_numeric",
            {
                "expected": 100,
                "actual": 80,
                "unit": "kN",
                "check_id": "CHECK-FAIL",
            },
        )

        # Tool execution succeeded; engineering comparison failed.
        self.assertTrue(result["success"])
        self.assertEqual(
            result["verification"]["status"],
            "failed",
        )

        status = await self.call_tool(
            agent,
            "structura_status",
            {},
        )

        self.assertEqual(status["verification"]["failed"], 1)

    async def test_invalid_arguments_return_controlled_error(self):
        agent, _ = self.create_agent()

        result = await self.call_tool(
            agent,
            "convert_units",
            {
                "value": 10,
                "source_unit": "m",
            },
        )

        self.assertFalse(result["success"])
        self.assertIn("error", result)

    async def test_unknown_tool_returns_controlled_error(self):
        agent, _ = self.create_agent()

        output = await agent.run_tool(
            "structura_nonexistent_tool",
            {},
        )

        self.assertIn("there is no tool named", output)


if __name__ == "__main__":
    unittest.main()
