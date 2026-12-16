"""Agent-level integration tests for STRUCTURA task planning."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import serve


class MockPlannerSession:
    def __init__(self):
        self.workdir = "/task"
        self.logs = []

    async def log(self, message):
        self.logs.append(message)


class PlannerAgentIntegrationTests(unittest.IsolatedAsyncioTestCase):
    def create_agent(self):
        session = MockPlannerSession()
        return serve.Agent(session), session

    async def call_tool(self, agent, name, arguments=None):
        output = await agent.run_tool(name, arguments or {})
        try:
            return json.loads(output)
        except (TypeError, json.JSONDecodeError):
            self.fail(f"Expected JSON output from {name}: {output}")

    async def initialize(self, agent):
        return await self.call_tool(
            agent,
            "initialize_task_plan",
            {"task_id": "PLE-001", "title": "Structural assessment"},
        )

    def test_all_eight_planner_tools_are_registered(self):
        agent, _ = self.create_agent()
        names = {
            item.get("function", {}).get("name")
            for item in agent.tools
        }
        expected = {
            "initialize_task_plan",
            "add_task_step",
            "get_task_plan",
            "start_task_step",
            "complete_task_step",
            "block_task_step",
            "require_task_step_review",
            "reset_task_step",
        }
        self.assertTrue(expected.issubset(names))

    async def test_planner_is_not_initialized_by_default(self):
        agent, _ = self.create_agent()
        status = await self.call_tool(agent, "structura_status")
        self.assertFalse(status["planner"]["initialized"])

    async def test_initialize_plan(self):
        agent, _ = self.create_agent()
        result = await self.initialize(agent)
        self.assertTrue(result["success"])
        self.assertEqual(result["plan"]["task_id"], "PLE-001")
        self.assertTrue(result["plan"]["valid"])

    async def test_duplicate_initialization_is_rejected(self):
        agent, _ = self.create_agent()
        await self.initialize(agent)
        result = await self.call_tool(
            agent,
            "initialize_task_plan",
            {"task_id": "PLE-002", "title": "Replacement"},
        )
        self.assertFalse(result["success"])

    async def test_add_step_and_inspect_plan(self):
        agent, _ = self.create_agent()
        await self.initialize(agent)
        result = await self.call_tool(
            agent,
            "add_task_step",
            {
                "step_id": "inspect",
                "description": "Inspect source drawings",
                "required_inputs": ["drawings.pdf"],
                "expected_deliverables": ["inspection_notes.md"],
            },
        )
        self.assertTrue(result["success"])
        self.assertTrue(result["plan_valid"])

        plan = await self.call_tool(agent, "get_task_plan")
        self.assertEqual(plan["total_steps"], 1)
        self.assertTrue(plan["valid"])
        self.assertEqual(plan["steps"]["inspect"]["status"], "pending")

    async def test_future_dependency_is_reported_then_resolved(self):
        agent, _ = self.create_agent()
        await self.initialize(agent)

        first = await self.call_tool(
            agent,
            "add_task_step",
            {
                "step_id": "calculate",
                "description": "Calculate design loads",
                "dependencies": ["inspect"],
            },
        )
        self.assertTrue(first["success"])
        self.assertFalse(first["plan_valid"])

        second = await self.call_tool(
            agent,
            "add_task_step",
            {
                "step_id": "inspect",
                "description": "Inspect source drawings",
            },
        )
        self.assertTrue(second["plan_valid"])

        plan = await self.call_tool(agent, "get_task_plan")
        self.assertTrue(plan["valid"])

    async def test_unfinished_dependency_prevents_start(self):
        agent, _ = self.create_agent()
        await self.initialize(agent)

        await self.call_tool(
            agent,
            "add_task_step",
            {"step_id": "inspect", "description": "Inspect drawings"},
        )
        await self.call_tool(
            agent,
            "add_task_step",
            {
                "step_id": "calculate",
                "description": "Calculate loads",
                "dependencies": ["inspect"],
            },
        )

        result = await self.call_tool(
            agent,
            "start_task_step",
            {"step_id": "calculate"},
        )
        self.assertFalse(result["success"])

    async def test_dependency_execution_sequence(self):
        agent, _ = self.create_agent()
        await self.initialize(agent)

        await self.call_tool(
            agent,
            "add_task_step",
            {"step_id": "inspect", "description": "Inspect drawings"},
        )
        await self.call_tool(
            agent,
            "add_task_step",
            {
                "step_id": "calculate",
                "description": "Calculate loads",
                "dependencies": ["inspect"],
            },
        )

        started = await self.call_tool(
            agent, "start_task_step", {"step_id": "inspect"}
        )
        self.assertEqual(started["step"]["status"], "in_progress")

        completed = await self.call_tool(
            agent,
            "complete_task_step",
            {"step_id": "inspect", "notes": "Source reviewed"},
        )
        self.assertEqual(completed["step"]["status"], "completed")

        next_step = await self.call_tool(
            agent, "start_task_step", {"step_id": "calculate"}
        )
        self.assertEqual(next_step["step"]["status"], "in_progress")

    async def test_block_and_reset_step(self):
        agent, _ = self.create_agent()
        await self.initialize(agent)
        await self.call_tool(
            agent,
            "add_task_step",
            {"step_id": "inspect", "description": "Inspect drawings"},
        )

        blocked = await self.call_tool(
            agent,
            "block_task_step",
            {"step_id": "inspect", "reason": "Drawing is missing"},
        )
        self.assertEqual(blocked["step"]["status"], "blocked")

        reset = await self.call_tool(
            agent,
            "reset_task_step",
            {"step_id": "inspect", "reason": "Drawing was supplied"},
        )
        self.assertEqual(reset["step"]["status"], "pending")

    async def test_review_required_state(self):
        agent, _ = self.create_agent()
        await self.initialize(agent)
        await self.call_tool(
            agent,
            "add_task_step",
            {"step_id": "inspect", "description": "Inspect drawings"},
        )

        result = await self.call_tool(
            agent,
            "require_task_step_review",
            {"step_id": "inspect", "reason": "Ambiguous drawing dimension"},
        )
        self.assertEqual(result["step"]["status"], "review_required")

    async def test_planner_tools_require_initialization(self):
        agent, _ = self.create_agent()
        result = await self.call_tool(
            agent,
            "add_task_step",
            {"step_id": "inspect", "description": "Inspect drawings"},
        )
        self.assertFalse(result["success"])


if __name__ == "__main__":
    unittest.main()
