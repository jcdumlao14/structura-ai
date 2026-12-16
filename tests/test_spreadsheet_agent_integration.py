import base64
import json
import unittest

import serve
import taskbridge

from test_spreadsheet_intelligence import make_workbook


class MockSpreadsheetSession:
    def __init__(self, files=None, exceptions=None):
        self.workdir = "/task"
        self.files = files or {}
        self.exceptions = exceptions or {}
        self.reads = []
        self.logs = []

    async def log(self, message):
        self.logs.append(message)

    async def read_result(self, path):
        self.reads.append(path)
        if path in self.exceptions:
            raise self.exceptions[path]
        if path not in self.files:
            return {"ok": False, "error": "No such file"}
        data = self.files[path]
        return {
            "ok": True,
            "content_b64": base64.b64encode(data).decode("ascii"),
            "size": len(data),
            "truncated": False,
        }


class SpreadsheetAgentIntegrationTests(unittest.IsolatedAsyncioTestCase):
    def create_agent(self, files=None, exceptions=None):
        session = MockSpreadsheetSession(files, exceptions)
        return serve.Agent(session), session

    async def test_spreadsheet_tool_is_registered(self):
        agent, _ = self.create_agent()
        names = {
            item.get("function", {}).get("name")
            for item in agent.tools
        }
        self.assertIn("inspect_spreadsheet", names)

    async def test_agent_inspects_workbook(self):
        agent, session = self.create_agent({
            "/task/design.xlsx": make_workbook(),
        })
        output = await agent.run_tool(
            "inspect_spreadsheet", {"path": "design.xlsx"}
        )
        result = json.loads(output)

        self.assertTrue(result["success"])
        self.assertEqual(result["source_file"], "design.xlsx")
        self.assertEqual(session.reads, ["/task/design.xlsx"])
        self.assertTrue(session.logs)

    async def test_agent_rejects_unsafe_path(self):
        agent, session = self.create_agent()
        output = await agent.run_tool(
            "inspect_spreadsheet", {"path": "../outside.xlsx"}
        )
        self.assertIn("error: spreadsheet inspection failed:", output)
        self.assertEqual(session.reads, [])

    async def test_agent_propagates_cancellation(self):
        agent, session = self.create_agent(
            exceptions={"/task/design.xlsx": taskbridge.Cancelled()}
        )
        with self.assertRaises(taskbridge.Cancelled):
            await agent.run_tool(
                "inspect_spreadsheet", {"path": "design.xlsx"}
            )
        self.assertEqual(session.reads, ["/task/design.xlsx"])


if __name__ == "__main__":
    unittest.main()
