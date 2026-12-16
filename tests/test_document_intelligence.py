import asyncio
import base64
from io import BytesIO
import unittest

from harness import EvidenceLedger  # Adds src to sys.path.
from pypdf import PdfWriter
from pypdf.generic import (
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
)

from structura.document_intelligence import (
    MAX_FILE_BYTES,
    build_pdf_extraction_tool,
    extract_pdf_text,
    validate_pdf_path,
)


def make_pdf(page_texts, password=None):
    writer = PdfWriter()

    for text in page_texts:
        page = writer.add_blank_page(width=612, height=792)

        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        font_ref = writer._add_object(font)

        resources = DictionaryObject({
            NameObject("/Font"): DictionaryObject({
                NameObject("/F1"): font_ref,
            })
        })
        page[NameObject("/Resources")] = resources

        stream = DecodedStreamObject()
        safe_text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream.set_data(
            f"BT /F1 12 Tf 72 720 Td ({safe_text}) Tj ET".encode("ascii")
        )
        page[NameObject("/Contents")] = writer._add_object(stream)

    if password:
        writer.encrypt(password)

    output = BytesIO()
    writer.write(output)
    return output.getvalue()


class FakeSession:
    def __init__(self, data=None, result=None):
        self.data = data
        self.result = result
        self.paths = []

    async def read_result(self, path):
        self.paths.append(path)

        if self.result is not None:
            return self.result

        return {
            "ok": True,
            "truncated": False,
            "size": len(self.data),
            "content_b64": base64.b64encode(self.data).decode("ascii"),
        }


class DocumentIntelligenceTests(unittest.IsolatedAsyncioTestCase):
    def test_tool_definition(self):
        tool = build_pdf_extraction_tool()
        self.assertEqual(tool["function"]["name"], "extract_pdf_text")
        self.assertIn("path", tool["function"]["parameters"]["required"])

    def test_path_resolution(self):
        self.assertEqual(
            validate_pdf_path("/task/project", "plans/design.pdf"),
            "/task/project/plans/design.pdf",
        )

    def test_absolute_path_rejected(self):
        with self.assertRaises(ValueError):
            validate_pdf_path("/task/project", "/etc/passwd.pdf")

    def test_parent_traversal_rejected(self):
        with self.assertRaises(ValueError):
            validate_pdf_path("/task/project", "../secret.pdf")

    def test_wrong_extension_rejected(self):
        with self.assertRaises(ValueError):
            validate_pdf_path("/task/project", "report.docx")

    def test_empty_path_rejected(self):
        with self.assertRaises(ValueError):
            validate_pdf_path("/task/project", "")

    def test_extracts_page_text_and_provenance(self):
        session = FakeSession(make_pdf(["Foundation design", "Beam schedule"]))

        result = asyncio.run(extract_pdf_text(
            session, "/task/project", "plans/design.pdf"
        ))

        self.assertTrue(result["success"])
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["total_pages"], 2)
        self.assertEqual(result["extracted_pages"], [1, 2])
        self.assertIn("Foundation design", result["pages"][0]["text"])
        self.assertIn("Beam schedule", result["pages"][1]["text"])
        self.assertEqual(session.paths, ["/task/project/plans/design.pdf"])

    def test_page_range_is_bounded(self):
        session = FakeSession(make_pdf(["Page one", "Page two", "Page three"]))

        result = asyncio.run(extract_pdf_text(
            session,
            "/task/project",
            "report.pdf",
            start_page=2,
            max_pages=1,
        ))

        self.assertEqual(result["extracted_pages"], [2])
        self.assertIn("Page two", result["pages"][0]["text"])

    def test_start_page_beyond_document_rejected(self):
        session = FakeSession(make_pdf(["Only page"]))

        result = asyncio.run(extract_pdf_text(
            session, "/task/project", "report.pdf", start_page=2
        ))

        self.assertEqual(result["status"], "page_out_of_range")
        self.assertFalse(result["success"])

    def test_invalid_boolean_page_limit_rejected(self):
        session = FakeSession(make_pdf(["Page"]))

        with self.assertRaises(ValueError):
            asyncio.run(extract_pdf_text(
                session, "/task/project", "report.pdf", max_pages=True
            ))

    def test_encrypted_pdf_reported(self):
        session = FakeSession(make_pdf(["Secret"], password="secret"))

        result = asyncio.run(extract_pdf_text(
            session, "/task/project", "locked.pdf"
        ))

        self.assertEqual(result["status"], "encrypted_pdf")

    def test_malformed_pdf_reported(self):
        session = FakeSession(b"this is not a PDF")

        result = asyncio.run(extract_pdf_text(
            session, "/task/project", "broken.pdf"
        ))

        self.assertEqual(result["status"], "invalid_pdf")

    def test_oversized_remote_file_reported_without_parsing(self):
        session = FakeSession(result={
            "ok": True,
            "truncated": True,
            "size": MAX_FILE_BYTES + 1,
        })

        result = asyncio.run(extract_pdf_text(
            session, "/task/project", "large.pdf"
        ))

        self.assertEqual(result["status"], "file_too_large")
        self.assertEqual(result["size_bytes"], MAX_FILE_BYTES + 1)

    def test_remote_read_error_reported(self):
        session = FakeSession(result={
            "ok": False,
            "error": "file not found",
        })

        result = asyncio.run(extract_pdf_text(
            session, "/task/project", "missing.pdf"
        ))

        self.assertEqual(result["status"], "read_error")

    def test_empty_pdf_file_reported(self):
        session = FakeSession(b"")

        result = asyncio.run(extract_pdf_text(
            session, "/task/project", "empty.pdf"
        ))

        self.assertEqual(result["status"], "empty_file")

    def test_scanned_or_blank_pdf_reported(self):
        session = FakeSession(make_pdf([""]))

        result = asyncio.run(extract_pdf_text(
            session, "/task/project", "scanned.pdf"
        ))

        self.assertEqual(result["status"], "no_extractable_text")
        self.assertTrue(result["possible_scanned_document"])
        self.assertEqual(result["empty_text_pages"], [1])

    def test_character_limit_is_enforced(self):
        session = FakeSession(make_pdf(["A" * 3000]))

        result = asyncio.run(extract_pdf_text(
            session,
            "/task/project",
            "long.pdf",
            max_chars=1000,
        ))

        self.assertLessEqual(result["characters_extracted"], 1000)
        self.assertTrue(result["truncated"])

    def test_no_remote_read_for_invalid_path(self):
        session = FakeSession(make_pdf(["Page"]))

        with self.assertRaises(ValueError):
            asyncio.run(extract_pdf_text(
                session, "/task/project", "../outside.pdf"
            ))

        self.assertEqual(session.paths, [])


if __name__ == "__main__":
    unittest.main()
