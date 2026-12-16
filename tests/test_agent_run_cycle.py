import json
import unittest
from unittest.mock import AsyncMock, patch

# Load the compatibility shim so src/structura is importable.
from harness import EvidenceLedger
import serve


class FakeEngineeringSession:
    """Minimal evaluator session for testing the agent orchestration loop."""

    def __init__(self):
        self.workdir = "/workspace"
        self.instruction = (
            "Inspect the engineering inputs, record the supplied evidence, "
            "and summarize what was recorded."
        )
        self.mcp_servers = []
        self.final_message = ""
        self.logs = []

    def time_left(self):
        return None

    async def log(self, message):
        self.logs.append(message)


def make_tool_reply():
    """Build a real Reply containing a simulated evidence tool call."""
    reply = serve.Reply()
    reply.finish = "tool_calls"
    reply.calls[0] = {
        "id": "call_structura_001",
        "name": "record_evidence",
        "arguments": json.dumps({
            "evidence_id": "EV-001",
            "source_file": "input/design.xlsx",
            "location": "Sheet1!B4",
            "claim": "The specified design load is 250 kN.",
            "value": 250,
            "unit": "kN",
            "calculation_method": "Recorded from the supplied design input.",
            "metadata": {
                "source_type": "engineering_spreadsheet",
                "test_case": "agent_run_cycle",
            },
        }),
        "extra": {},
        "function_extra": {},
    }
    return reply


def make_completion_reply():
    """Build a real Reply containing a completion-check tool call."""
    reply = serve.Reply()
    reply.finish = "tool_calls"
    reply.calls[0] = {
        "id": "call_completion_001",
        "name": "structura_completion_check",
        "arguments": json.dumps({
            "required_deliverables": ["result.txt"],
        }),
        "extra": {},
        "function_extra": {},
    }
    return reply


def make_final_reply():
    """Build a real Reply containing a simulated final model response."""
    reply = serve.Reply()
    reply.text = make_final_expected_text()
    reply.finish = "stop"
    return reply


def make_final_expected_text():
    return (
        "I recorded evidence EV-001 from input/design.xlsx, "
        "Sheet1!B4. The specified design load is 250 kN."
    )


def make_completion_report(status="complete", issues=None):
    return {
        "status": status,
        "complete": status == "complete",
        "checked_deliverables": ["result.txt"],
        "issues": issues or [],
    }


class GroqCompatibilityTests(unittest.TestCase):

    def test_removes_assistant_channel_and_preserves_provider_metadata(self):
        original = {
            "role": "assistant",
            "channel": "analysis",
            "reasoning_content": "private reasoning",
            "content": "Working",
            "tool_calls": [{"id": "call_1"}],
            "extra_content": {"signature": "preserve-me"},
        }
        messages = [original]
        result = serve.groq_compatible_messages(messages)

        self.assertNotIn("channel", result[0])
        self.assertNotIn("reasoning_content", result[0])
        self.assertEqual(result[0]["content"], "Working")
        self.assertEqual(result[0]["tool_calls"], original["tool_calls"])
        self.assertEqual(result[0]["extra_content"], original["extra_content"])
        self.assertIn("channel", original)
        self.assertIn("reasoning_content", original)
        self.assertIsNot(result[0], original)

    def test_leaves_non_assistant_messages_unchanged(self):
        user_message = {"role": "user", "channel": "custom", "content": "Hello"}
        result = serve.groq_compatible_messages([user_message])
        self.assertIs(result[0], user_message)
        self.assertEqual(result[0]["channel"], "custom")


class AgentRunCycleTests(unittest.IsolatedAsyncioTestCase):

    async def test_model_tool_result_completion_check_final_response_cycle(self):
        session = FakeEngineeringSession()
        agent = serve.Agent(session)

        self.assertIsInstance(agent.structura.ledger, EvidenceLedger)
        self.assertEqual(len(agent.structura.ledger), 0)

        report = make_completion_report()
        mocked_complete = AsyncMock(
            side_effect=[
                make_tool_reply(),
                make_final_reply(),
                make_completion_reply(),
                make_final_reply(),
            ]
        )
        agent.complete = mocked_complete

        with patch(
            "serve.assess_remote_completion",
            new=AsyncMock(return_value=json.dumps(report)),
        ):
            result = await agent.run()

        self.assertEqual(mocked_complete.await_count, 4)
        self.assertEqual(len(agent.structura.ledger), 1)

        evidence = list(agent.structura.ledger)[0]
        self.assertEqual(evidence.evidence_id, "EV-001")
        self.assertEqual(evidence.source_file, "input/design.xlsx")
        self.assertEqual(evidence.location, "Sheet1!B4")
        self.assertEqual(evidence.value, 250)
        self.assertEqual(evidence.unit, "kN")

        self.assertTrue(result.startswith(make_final_expected_text()))
        self.assertIn("completion status: COMPLETE", result)
        self.assertEqual(session.final_message, result)
        self.assertEqual(agent.completion_report["status"], "complete")
        self.assertEqual(
            agent.completion_checked_revision,
            agent.completion_revision,
        )

        assistant_tool_messages = [
            message for message in agent.messages
            if message.get("role") == "assistant"
            and message.get("tool_calls")
        ]
        self.assertEqual(len(assistant_tool_messages), 2)

        tool_messages = [
            message for message in agent.messages
            if message.get("role") == "tool"
        ]
        self.assertEqual(len(tool_messages), 2)
        self.assertEqual(
            tool_messages[0]["tool_call_id"],
            "call_structura_001",
        )
        self.assertTrue(json.loads(tool_messages[0]["content"])["success"])
        self.assertEqual(
            tool_messages[1]["tool_call_id"],
            "call_completion_001",
        )
        self.assertEqual(
            json.loads(tool_messages[1]["content"])["status"],
            "complete",
        )

        roles = [message["role"] for message in agent.messages]
        self.assertEqual(
            roles,
            [
                "system", "user", "assistant", "tool",
                "assistant", "user", "assistant", "tool",
                "assistant",
            ],
        )

    async def test_skipped_completion_check_returns_unverified(self):
        session = FakeEngineeringSession()
        agent = serve.Agent(session)
        mocked_complete = AsyncMock(
            side_effect=[make_final_reply(), make_final_reply()]
        )
        agent.complete = mocked_complete

        result = await agent.run()

        self.assertEqual(mocked_complete.await_count, 2)
        self.assertIn("completion status: UNVERIFIED", result)
        self.assertIsNone(agent.completion_report)
        self.assertEqual(agent.completion_checked_revision, -1)

    async def test_incomplete_completion_report_is_preserved(self):
        session = FakeEngineeringSession()
        agent = serve.Agent(session)
        report = make_completion_report(
            "incomplete",
            ["Required deliverable is missing."],
        )
        agent.complete = AsyncMock(
            side_effect=[
                make_final_reply(),
                make_completion_reply(),
                make_final_reply(),
            ]
        )

        with patch(
            "serve.assess_remote_completion",
            new=AsyncMock(return_value=json.dumps(report)),
        ):
            result = await agent.run()

        self.assertIn("completion status: INCOMPLETE", result)
        self.assertIn("Required deliverable is missing.", result)
        self.assertEqual(agent.completion_report["status"], "incomplete")

    async def test_tool_call_after_completion_check_invalidates_report(self):
        session = FakeEngineeringSession()
        agent = serve.Agent(session)
        report = make_completion_report()

        agent.complete = AsyncMock(
            side_effect=[
                make_completion_reply(),
                make_tool_reply(),
                make_final_reply(),
                make_final_reply(),
            ]
        )

        with patch(
            "serve.assess_remote_completion",
            new=AsyncMock(return_value=json.dumps(report)),
        ):
            result = await agent.run()

        self.assertEqual(agent.completion_revision, 1)
        self.assertEqual(agent.completion_checked_revision, 0)
        self.assertIn("completion status: UNVERIFIED", result)

    async def test_malformed_completion_report_cannot_verify_completion(self):
        session = FakeEngineeringSession()
        agent = serve.Agent(session)

        agent.complete = AsyncMock(
            side_effect=[
                make_completion_reply(),
                make_final_reply(),
                make_final_reply(),
            ]
        )

        with patch(
            "serve.assess_remote_completion",
            new=AsyncMock(return_value="not valid JSON"),
        ):
            result = await agent.run()

        self.assertIn("completion status: UNVERIFIED", result)
        self.assertIsNone(agent.completion_report)
        self.assertEqual(agent.completion_checked_revision, -1)

    async def test_deadline_finish_returns_unverified_without_extra_tool_check(self):
        session = FakeEngineeringSession()
        agent = serve.Agent(session)
        mocked_complete = AsyncMock(return_value=make_final_reply())
        agent.complete = mocked_complete

        result = await agent.finish("Time is almost up.")

        self.assertEqual(mocked_complete.await_count, 1)
        self.assertIn("completion status: UNVERIFIED", result)
        self.assertIn(make_final_expected_text(), result)
        self.assertIsNone(agent.completion_report)


if __name__ == "__main__":
    unittest.main(verbosity=2)
