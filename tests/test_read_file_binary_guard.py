import unittest

import serve


class ReadFileSession:
    def __init__(self, data):
        self.data = data
        self.workdir = "/task"
        self.read_count = 0

    async def read_file(self, path):
        self.read_count += 1
        return self.data


class ReadFileBinaryGuardTests(unittest.IsolatedAsyncioTestCase):
    async def read(self, path, data):
        agent = serve.Agent(ReadFileSession(data))
        return await agent.read_file(path)

    async def test_xlsx_extension_is_routed_to_spreadsheet_tool(self):
        result = await self.read("design.xlsx", b"PK\x03\x04workbook")
        self.assertIn("inspect_spreadsheet", result)
        self.assertNotIn("workbook", result)

    async def test_xlsx_extension_is_rejected_before_file_read(self):
        session = ReadFileSession(b"PK\\x03\\x04workbook")
        agent = serve.Agent(session)

        result = await agent.read_file("design.xlsx")

        self.assertIn("inspect_spreadsheet", result)
        self.assertEqual(session.read_count, 0)

    async def test_xlsx_zip_signature_is_not_returned_as_text(self):
        result = await self.read("unknown.data", b"PK\x03\x04binary")
        self.assertIn("binary file", result)
        self.assertNotIn("PK", result)

    async def test_pdf_extension_is_routed_to_pdf_tool(self):
        result = await self.read("plans.pdf", b"%PDF-1.7\ncontent")
        self.assertIn("extract_pdf_text", result)
        self.assertNotIn("%PDF", result)

    async def test_pdf_signature_is_detected_without_extension(self):
        result = await self.read("plans.dat", b"%PDF-1.7\ncontent")
        self.assertIn("extract_pdf_text", result)

    async def test_null_byte_binary_is_rejected(self):
        result = await self.read("unknown.dat", b"header\x00binary")
        self.assertIn("binary file", result)

    async def test_plain_text_is_preserved(self):
        result = await self.read("notes.txt", b"Structural design notes")
        self.assertEqual(result, "Structural design notes")


if __name__ == "__main__":
    unittest.main()
