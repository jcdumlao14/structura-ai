"""Tests for remote STRUCTURA completion assessment."""

import json
import unittest

import taskbridge

from structura.agent_tools import StructuraToolbox
from structura.remote_completion import (
    assess_remote_completion,
    build_remote_completion_tool,
)


class FakeSession:
    def __init__(self, results=None):
        self.results = results or {}
        self.paths = []

    async def read_result(self, path):
        self.paths.append(path)
        return self.results.get(
            path,
            {"ok": False, "error": "No such file or directory"},
        )


class RemoteCompletionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.workdir = "/task"
        self.toolbox = StructuraToolbox()

    async def assess(self, session, paths):
        raw = await assess_remote_completion(
            session,
            self.workdir,
            paths,
            self.toolbox,
        )
        return json.loads(raw)

    async def test_complete_when_all_deliverables_exist(self):
        session = FakeSession({
            "/task/report.pdf": {"ok": True, "size": 1024},
            "/task/results.xlsx": {"ok": True, "size": 512},
        })

        report = await self.assess(
            session,
            ["report.pdf", "results.xlsx"],
        )

        self.assertEqual(report["status"], "complete")
        self.assertTrue(report["complete"])
        self.assertEqual(len(report["checked_deliverables"]), 2)

    async def test_missing_deliverable_is_incomplete(self):
        session = FakeSession({
            "/task/report.pdf": {"ok": True, "size": 100},
        })

        report = await self.assess(
            session,
            ["report.pdf", "missing.xlsx"],
        )

        self.assertEqual(report["status"], "incomplete")
        self.assertFalse(report["complete"])
        self.assertTrue(
            any("Missing deliverable" in x for x in report["issues"])
        )

    async def test_empty_deliverable_is_incomplete(self):
        session = FakeSession({
            "/task/report.pdf": {"ok": True, "size": 0},
        })

        report = await self.assess(session, ["report.pdf"])

        self.assertEqual(report["status"], "incomplete")
        self.assertTrue(
            any("Empty deliverable" in x for x in report["issues"])
        )

    async def test_absolute_path_is_rejected(self):
        session = FakeSession()

        report = await self.assess(
            session,
            ["/outside/report.pdf"],
        )

        self.assertEqual(report["status"], "incomplete")
        self.assertEqual(session.paths, [])
        self.assertTrue(
            any("Unsafe" in x for x in report["issues"])
        )

    async def test_parent_traversal_is_rejected(self):
        session = FakeSession()

        report = await self.assess(
            session,
            ["../outside/report.pdf"],
        )

        self.assertEqual(report["status"], "incomplete")
        self.assertEqual(session.paths, [])

    async def test_no_deliverables_cannot_be_complete(self):
        session = FakeSession()

        report = await self.assess(session, [])

        self.assertEqual(report["status"], "incomplete")
        self.assertFalse(report["complete"])

    async def test_inspection_error_requires_review(self):
        session = FakeSession({
            "/task/report.pdf": {
                "ok": False,
                "error": "Permission denied",
            },
        })

        report = await self.assess(session, ["report.pdf"])

        self.assertEqual(report["status"], "review_required")
        self.assertTrue(
            any("Unable to inspect" in x for x in report["issues"])
        )

    async def test_failed_verification_requires_review(self):
        self.toolbox.verifier.check_numeric(
            expected=100,
            actual=80,
            unit="kN",
        )

        session = FakeSession({
            "/task/report.pdf": {"ok": True, "size": 100},
        })

        report = await self.assess(session, ["report.pdf"])

        self.assertEqual(report["status"], "review_required")
        self.assertTrue(
            any("Verification failed" in x for x in report["issues"])
        )

    async def test_recovery_escalation_requires_review(self):
        self.toolbox.recovery.decide(
            "operation-1",
            "permission denied",
        )

        session = FakeSession({
            "/task/report.pdf": {"ok": True, "size": 100},
        })

        report = await self.assess(session, ["report.pdf"])

        self.assertEqual(report["status"], "review_required")
        self.assertTrue(
            any("Recovery requires review" in x for x in report["issues"])
        )

    async def test_evaluator_cancellation_propagates(self):
        class CancelledSession(FakeSession):
            async def read_result(self, path):
                self.paths.append(path)
                raise taskbridge.Cancelled(
                    "Evaluator cancelled the task"
                )

        session = CancelledSession()

        with self.assertRaises(taskbridge.Cancelled):
            await self.assess(session, ["report.pdf"])

    async def test_pending_plan_step_makes_completion_incomplete(self):
        self.toolbox.initialize_task_plan("task-1", "Engineering task")
        self.toolbox.add_task_step("step-1", "Inspect source documents")

        session = FakeSession({
            "/task/report.pdf": {"ok": True, "size": 100},
        })

        report = await self.assess(session, ["report.pdf"])

        self.assertEqual(report["status"], "incomplete")
        self.assertTrue(
            any("not completed" in issue for issue in report["issues"])
        )

    async def test_in_progress_plan_step_makes_completion_incomplete(self):
        self.toolbox.initialize_task_plan("task-1", "Engineering task")
        self.toolbox.add_task_step("step-1", "Inspect source documents")
        self.toolbox.start_task_step("step-1")

        session = FakeSession({
            "/task/report.pdf": {"ok": True, "size": 100},
        })

        report = await self.assess(session, ["report.pdf"])

        self.assertEqual(report["status"], "incomplete")
        self.assertTrue(
            any("in_progress" in issue for issue in report["issues"])
        )

    async def test_blocked_plan_step_requires_review(self):
        self.toolbox.initialize_task_plan("task-1", "Engineering task")
        self.toolbox.add_task_step("step-1", "Inspect source documents")
        self.toolbox.block_task_step("step-1", "Required input is missing")

        session = FakeSession({
            "/task/report.pdf": {"ok": True, "size": 100},
        })

        report = await self.assess(session, ["report.pdf"])

        self.assertEqual(report["status"], "review_required")
        self.assertTrue(
            any("requires attention" in issue for issue in report["issues"])
        )

    async def test_empty_plan_requires_review(self):
        self.toolbox.initialize_task_plan("task-1", "Engineering task")

        session = FakeSession({
            "/task/report.pdf": {"ok": True, "size": 100},
        })

        report = await self.assess(session, ["report.pdf"])

        self.assertEqual(report["status"], "review_required")
        self.assertTrue(
            any("contains no steps" in issue for issue in report["issues"])
        )

    async def test_invalid_plan_requires_review(self):
        self.toolbox.initialize_task_plan("task-1", "Engineering task")
        self.toolbox.add_task_step("step-1", "Inspect source documents")
        self.toolbox.planner.steps["corrupt"] = object()

        session = FakeSession({
            "/task/report.pdf": {"ok": True, "size": 100},
        })

        report = await self.assess(session, ["report.pdf"])

        self.assertEqual(report["status"], "review_required")
        self.assertTrue(
            any("Task plan is invalid" in issue for issue in report["issues"])
        )

    async def test_fully_completed_plan_allows_completion(self):
        self.toolbox.initialize_task_plan("task-1", "Engineering task")
        self.toolbox.add_task_step("step-1", "Inspect source documents")
        self.toolbox.start_task_step("step-1")
        self.toolbox.complete_task_step("step-1", "Inspection completed")

        session = FakeSession({
            "/task/report.pdf": {"ok": True, "size": 100},
        })

        report = await self.assess(session, ["report.pdf"])

        self.assertEqual(report["status"], "complete")
        self.assertTrue(report["complete"])

    async def test_tool_definition_is_valid(self):
        tool = build_remote_completion_tool()
        function = tool["function"]

        self.assertEqual(
            function["name"],
            "structura_completion_check",
        )

        self.assertIn(
            "required_deliverables",
            function["parameters"]["required"],
        )


if __name__ == "__main__":
    unittest.main()
