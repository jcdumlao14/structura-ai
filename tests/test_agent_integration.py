"""End-to-end tests for STRUCTURA's remote completion agent integration."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SRC))

import serve


class MockPLESession:
    """Simulates the evaluator filesystem and logging interface."""

    def __init__(self, files=None, errors=None):
        self.workdir = "/task"
        self.files = files or {}
        self.errors = errors or {}
        self.logs = []
        self.reads = []

    async def log(self, message):
        self.logs.append(message)

    async def read_result(self, path):
        self.reads.append(path)

        if path in self.errors:
            return {"ok": False, "error": self.errors[path]}

        if path not in self.files:
            return {"ok": False, "error": "No such file or directory"}

        return {
            "ok": True,
            "size": self.files[path],
            "truncated": False,
        }


class RemoteCompletionAgentIntegrationTests(
    unittest.IsolatedAsyncioTestCase
):
    def create_agent(self, files=None, errors=None):
        session = MockPLESession(files=files, errors=errors)
        return serve.Agent(session), session

    async def call_completion(self, agent, paths):
        output = await agent.run_tool(
            "structura_completion_check",
            {"required_deliverables": paths},
        )
        return json.loads(output)

    def test_completion_tool_is_registered(self):
        agent, _ = self.create_agent()

        names = {
            item.get("function", {}).get("name")
            for item in agent.tools
        }

        self.assertIn("structura_completion_check", names)

    async def test_agent_reports_complete_deliverables(self):
        agent, session = self.create_agent(
            files={
                "/task/report.pdf": 1200,
                "/task/calculations.xlsx": 800,
            }
        )

        report = await self.call_completion(
            agent,
            ["report.pdf", "calculations.xlsx"],
        )

        self.assertEqual(report["status"], "complete")
        self.assertTrue(report["complete"])
        self.assertEqual(
            set(report["checked_deliverables"]),
            {"report.pdf", "calculations.xlsx"},
        )
        self.assertTrue(session.logs)

    async def test_agent_reports_missing_deliverable(self):
        agent, _ = self.create_agent(
            files={"/task/report.pdf": 1200}
        )

        report = await self.call_completion(
            agent,
            ["report.pdf", "calculations.xlsx"],
        )

        self.assertEqual(report["status"], "incomplete")
        self.assertFalse(report["complete"])
        self.assertTrue(
            any("Missing deliverable" in issue
                for issue in report["issues"])
        )

    async def test_agent_reports_empty_deliverable(self):
        agent, _ = self.create_agent(
            files={"/task/report.pdf": 0}
        )

        report = await self.call_completion(
            agent,
            ["report.pdf"],
        )

        self.assertEqual(report["status"], "incomplete")
        self.assertTrue(
            any("Empty deliverable" in issue
                for issue in report["issues"])
        )

    async def test_failed_verification_requires_review(self):
        agent, _ = self.create_agent(
            files={"/task/report.pdf": 1200}
        )

        agent.structura.verifier.check_numeric(
            expected=100,
            actual=80,
            unit="kN",
        )

        report = await self.call_completion(
            agent,
            ["report.pdf"],
        )

        self.assertEqual(report["status"], "review_required")
        self.assertFalse(report["complete"])

    async def test_filesystem_inspection_error_requires_review(self):
        agent, _ = self.create_agent(
            errors={"/task/report.pdf": "Permission denied"}
        )

        report = await self.call_completion(
            agent,
            ["report.pdf"],
        )

        self.assertEqual(report["status"], "review_required")
        self.assertTrue(
            any("Unable to inspect" in issue
                for issue in report["issues"])
        )

    async def test_unsafe_path_is_rejected(self):
        agent, session = self.create_agent(
            files={"/task/report.pdf": 1200}
        )

        report = await self.call_completion(
            agent,
            ["../outside/report.pdf"],
        )

        self.assertEqual(report["status"], "incomplete")
        self.assertTrue(
            any("Unsafe deliverable path" in issue
                for issue in report["issues"])
        )
        self.assertEqual(session.reads, [])


if __name__ == "__main__":
    unittest.main()
