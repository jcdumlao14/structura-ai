"""End-to-end tests for STRUCTURA PDF agent integration."""

import base64
import json
import unittest

import serve
import taskbridge

from test_document_intelligence import make_pdf


class MockPDFSession:
    """Simulates the evaluator's remote file-read and logging interface."""

    def __init__(self, files=None, errors=None, exceptions=None):
        self.workdir = "/task"
        self.files = files or {}
        self.errors = errors or {}
        self.exceptions = exceptions or {}
        self.logs = []
        self.reads = []

    async def log(self, message):
        self.logs.append(message)

    async def read_result(self, path):
        self.reads.append(path)

        if path in self.exceptions:
            raise self.exceptions[path]

        if path in self.errors:
            return {"ok": False, "error": self.errors[path]}

        if path not in self.files:
            return {"ok": False, "error": "No such file or directory"}

        data = self.files[path]
        return {
            "ok": True,
            "content_b64": base64.b64encode(data).decode("ascii"),
            "size": len(data),
            "truncated": False,
        }


class PDFAgentIntegrationTests(unittest.IsolatedAsyncioTestCase):

    def create_agent(self, files=None, errors=None, exceptions=None):
        session = MockPDFSession(
            files=files,
            errors=errors,
            exceptions=exceptions,
        )
        return serve.Agent(session), session

    async def extract(self, agent, path="plans/design.pdf", **kwargs):
        args = {"path": path}
        args.update(kwargs)
        output = await agent.run_tool("extract_pdf_text", args)
        return output

    def test_pdf_tool_is_registered(self):
        agent, _ = self.create_agent()
        names = {
            item.get("function", {}).get("name")
            for item in agent.tools
        }
        self.assertIn("extract_pdf_text", names)

    async def test_agent_extracts_pdf_text_and_page_provenance(self):
        pdf = make_pdf(["Foundation design", "Beam schedule"])
        agent, session = self.create_agent({
            "/task/plans/design.pdf": pdf,
        })

        output = await self.extract(
            agent,
            start_page=1,
            max_pages=2,
        )
        result = json.loads(output)

        self.assertTrue(result["success"])
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["source_file"], "plans/design.pdf")
        self.assertEqual(
            result["extracted_pages"],
            [1, 2],
        )
        self.assertIn("Foundation design", result["pages"][0]["text"])
        self.assertIn("Beam schedule", result["pages"][1]["text"])
        self.assertEqual(session.reads, ["/task/plans/design.pdf"])
        self.assertTrue(session.logs)

        page_refs = result.get("pages", [])
        self.assertEqual(len(page_refs), 2)
        self.assertEqual(
            [page.get("page") for page in page_refs],
            [1, 2],
        )

    async def test_agent_rejects_invalid_path_without_remote_read(self):
        agent, session = self.create_agent()

        output = await self.extract(agent, "../outside/design.pdf")

        self.assertIn("error: PDF extraction failed:", output)
        self.assertEqual(session.reads, [])

    async def test_agent_reports_missing_pdf(self):
        agent, session = self.create_agent()

        output = await self.extract(agent)
        result = json.loads(output)

        self.assertFalse(result["success"])
        self.assertEqual(result["status"], "read_error")
        self.assertEqual(session.reads, ["/task/plans/design.pdf"])

    async def test_agent_reports_encrypted_pdf(self):
        pdf = make_pdf(["Confidential"], password="secret")
        agent, _ = self.create_agent({
            "/task/plans/design.pdf": pdf,
        })

        output = await self.extract(agent)
        result = json.loads(output)

        self.assertFalse(result["success"])
        self.assertEqual(result["status"], "encrypted_pdf")

    async def test_agent_reports_oversized_pdf_without_parsing(self):
        agent, session = self.create_agent()

        session.read_result = self._oversized_read_result

        output = await self.extract(agent)
        result = json.loads(output)

        self.assertFalse(result["success"])
        self.assertEqual(result["status"], "file_too_large")

    async def _oversized_read_result(self, path):
        self._oversized_path = path
        return {
            "ok": True,
            "size": 10 * 1024 * 1024 + 1,
            "truncated": True,
        }

    async def test_agent_reports_malformed_pdf(self):
        agent, _ = self.create_agent({
            "/task/plans/design.pdf": b"not a valid PDF",
        })

        output = await self.extract(agent)
        result = json.loads(output)

        self.assertFalse(result["success"])
        self.assertEqual(result["status"], "invalid_pdf")

    async def test_agent_propagates_evaluator_cancellation(self):
        agent, session = self.create_agent(
            exceptions={
                "/task/plans/design.pdf": taskbridge.Cancelled(),
            }
        )

        with self.assertRaises(taskbridge.Cancelled):
            await self.extract(agent)

        self.assertEqual(session.reads, ["/task/plans/design.pdf"])

    async def test_agent_reports_unexpected_remote_read_error(self):
        agent, session = self.create_agent(
            exceptions={
                "/task/plans/design.pdf": OSError("simulated read failure"),
            }
        )

        output = await self.extract(agent)
        result = json.loads(output)

        self.assertFalse(result["success"])
        self.assertEqual(result["status"], "read_error")
        self.assertIn("OSError", result["message"])
        self.assertTrue(session.logs)


if __name__ == "__main__":
    unittest.main()
