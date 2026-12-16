import asyncio
import json
import unittest

from harness import EvidenceLedger
from structura.project_inspector import (
    TOOL_NAME,
    build_project_inspector_tool,
    inspect_project_inventory,
)


class FakeSession:
    def __init__(self, response=None, workdir="/task/project"):
        self.workdir = workdir
        self.commands = []

        self.response = response or {
            "exit_code": 0,
            "output": json.dumps({
                "success": True,
                "root": workdir,
                "files": [{
                    "path": "plans/foundation.pdf",
                    "name": "foundation.pdf",
                    "extension": ".pdf",
                    "category": "pdf",
                    "size_bytes": 2048,
                }],
                "directories_scanned": 2,
                "files_scanned": 1,
                "categories": {"pdf": 1},
                "warnings": [],
                "truncated": False,
            }),
            "truncated": False,
            "timed_out": False,
        }

    async def exec(self, command, timeout_sec=120):
        self.commands.append((command, timeout_sec))
        return self.response


class ProjectInspectorTests(unittest.TestCase):

    def test_tool_definition(self):
        tool = build_project_inspector_tool()
        self.assertEqual(tool["function"]["name"], TOOL_NAME)

    def test_inventory_success(self):
        session = FakeSession()
        result = asyncio.run(inspect_project_inventory(session))

        self.assertTrue(result["success"])
        self.assertEqual(result["files_scanned"], 1)
        self.assertEqual(result["files"][0]["category"], "pdf")

    def test_remote_execution(self):
        session = FakeSession()
        asyncio.run(inspect_project_inventory(session))

        self.assertEqual(len(session.commands), 1)
        self.assertIn("python3 -c", session.commands[0][0])
        self.assertEqual(session.commands[0][1], 30)

    def test_workdir_with_spaces(self):
        session = FakeSession(workdir="/task/engineering project")
        asyncio.run(inspect_project_inventory(session))
        self.assertEqual(len(session.commands), 1)

    def test_relative_workdir_rejected(self):
        session = FakeSession(workdir="relative/path")
        with self.assertRaises(ValueError):
            asyncio.run(inspect_project_inventory(session))
        self.assertEqual(session.commands, [])

    def test_invalid_file_limit(self):
        with self.assertRaises(ValueError):
            asyncio.run(
                inspect_project_inventory(FakeSession(), max_files=0)
            )

    def test_boolean_file_limit(self):
        with self.assertRaises(ValueError):
            asyncio.run(
                inspect_project_inventory(FakeSession(), max_files=True)
            )

    def test_invalid_depth(self):
        with self.assertRaises(ValueError):
            asyncio.run(
                inspect_project_inventory(FakeSession(), max_depth=21)
            )

    def test_timeout(self):
        session = FakeSession({
            "exit_code": 124,
            "output": "",
            "timed_out": True,
            "truncated": False,
        })
        with self.assertRaisesRegex(RuntimeError, "timed out"):
            asyncio.run(inspect_project_inventory(session))

    def test_truncated_response(self):
        session = FakeSession({
            "exit_code": 0,
            "output": "{}",
            "timed_out": False,
            "truncated": True,
        })
        with self.assertRaisesRegex(RuntimeError, "truncated"):
            asyncio.run(inspect_project_inventory(session))

    def test_nonzero_exit(self):
        session = FakeSession({
            "exit_code": 2,
            "output": "directory error",
            "timed_out": False,
            "truncated": False,
        })
        with self.assertRaisesRegex(RuntimeError, "failed"):
            asyncio.run(inspect_project_inventory(session))

    def test_invalid_json(self):
        session = FakeSession({
            "exit_code": 0,
            "output": "not-json",
            "timed_out": False,
            "truncated": False,
        })
        with self.assertRaisesRegex(RuntimeError, "Invalid"):
            asyncio.run(inspect_project_inventory(session))

    def test_empty_output(self):
        session = FakeSession({
            "exit_code": 0,
            "output": "",
            "timed_out": False,
            "truncated": False,
        })
        with self.assertRaisesRegex(RuntimeError, "Empty"):
            asyncio.run(inspect_project_inventory(session))


if __name__ == "__main__":
    unittest.main()
