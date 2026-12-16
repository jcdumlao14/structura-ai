import asyncio
import base64
from io import BytesIO
import unittest

from openpyxl import Workbook

from structura.spreadsheet_intelligence import (
    MAX_FILE_BYTES,
    build_spreadsheet_inspection_tool,
    inspect_spreadsheet,
    validate_spreadsheet_path,
)


def make_workbook():
    book = Workbook()
    sheet = book.active
    sheet.title = "Structural"
    sheet["A1"] = "Member"
    sheet["B1"] = "Load (kN)"
    sheet["A2"] = "Beam B1"
    sheet["B2"] = 125.5
    sheet["B3"] = "=SUM(B2:B2)"
    hidden = book.create_sheet("Hidden Notes")
    hidden.sheet_state = "hidden"
    hidden["A1"] = "Internal note"
    output = BytesIO()
    book.save(output)
    book.close()
    return output.getvalue()


class FakeSession:
    def __init__(self, data=None, result=None, exception=None):
        self.data = data
        self.result = result
        self.exception = exception
        self.paths = []

    async def read_result(self, path):
        self.paths.append(path)
        if self.exception:
            raise self.exception
        if self.result is not None:
            return self.result
        return {
            "ok": True,
            "truncated": False,
            "size": len(self.data),
            "content_b64": base64.b64encode(self.data).decode("ascii"),
        }


class SpreadsheetIntelligenceTests(unittest.IsolatedAsyncioTestCase):
    def test_tool_definition(self):
        tool = build_spreadsheet_inspection_tool()
        self.assertEqual(tool["function"]["name"], "inspect_spreadsheet")
        self.assertIn("path", tool["function"]["parameters"]["required"])

    def test_path_resolution(self):
        self.assertEqual(
            validate_spreadsheet_path("/task", "design/model.xlsx"),
            "/task/design/model.xlsx",
        )

    def test_rejects_absolute_and_parent_paths(self):
        for path in ("/etc/passwd.xlsx", "../outside.xlsx"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                validate_spreadsheet_path("/task", path)

    def test_rejects_unsupported_extension(self):
        with self.assertRaises(ValueError):
            validate_spreadsheet_path("/task", "legacy.xls")

    def test_rejects_boolean_limit(self):
        session = FakeSession(make_workbook())
        with self.assertRaises(ValueError):
            asyncio.run(inspect_spreadsheet(
                session, "/task", "design.xlsx", max_cells=True
            ))

    async def test_extracts_values_formulas_and_provenance(self):
        session = FakeSession(make_workbook())
        result = await inspect_spreadsheet(session, "/task", "design.xlsx")

        self.assertTrue(result["success"])
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["source_file"], "design.xlsx")
        self.assertEqual(session.paths, ["/task/design.xlsx"])

        structural = result["sheets"][0]
        cells = {cell["cell"]: cell for cell in structural["cells"]}

        self.assertEqual(cells["B2"]["value"], 125.5)
        self.assertEqual(cells["B2"]["source_ref"], "Structural!B2")
        self.assertEqual(cells["B3"]["formula"], "=SUM(B2:B2)")
        self.assertIn("cached_value", cells["B3"])
        self.assertEqual(cells["B3"]["verification_status"], "unverified")

        hidden = result["sheets"][1]
        self.assertEqual(hidden["visibility"], "hidden")
        self.assertTrue(any("hidden" in warning.lower() for warning in result["warnings"]))

    async def test_cell_limit_is_enforced(self):
        result = await inspect_spreadsheet(
            FakeSession(make_workbook()),
            "/task",
            "design.xlsx",
            max_cells=2,
        )
        self.assertTrue(result["truncated"])
        self.assertEqual(result["status"], "partial")
        self.assertLessEqual(result["cells_scanned"], 2)

    async def test_oversized_file_is_rejected(self):
        session = FakeSession(result={
            "ok": True, "truncated": True, "size": MAX_FILE_BYTES + 1
        })
        result = await inspect_spreadsheet(session, "/task", "large.xlsx")
        self.assertEqual(result["status"], "file_too_large")

    async def test_malformed_workbook_is_reported(self):
        result = await inspect_spreadsheet(
            FakeSession(b"not an xlsx"),
            "/task",
            "broken.xlsx",
        )
        self.assertEqual(result["status"], "invalid_workbook")

    async def test_remote_read_error_is_reported(self):
        session = FakeSession(result={"ok": False, "error": "not found"})
        result = await inspect_spreadsheet(session, "/task", "missing.xlsx")
        self.assertEqual(result["status"], "read_error")

    async def test_invalid_path_does_not_read_remote_file(self):
        session = FakeSession(make_workbook())
        with self.assertRaises(ValueError):
            await inspect_spreadsheet(session, "/task", "../outside.xlsx")
        self.assertEqual(session.paths, [])

    async def test_empty_file_is_reported(self):
        result = await inspect_spreadsheet(
            FakeSession(b""), "/task", "empty.xlsx"
        )
        self.assertEqual(result["status"], "empty_file")




    async def test_xlsm_inspection_does_not_retain_vba_or_external_links(self):
        from unittest.mock import patch
        from openpyxl import load_workbook as original_load_workbook

        session = FakeSession(make_workbook())

        with patch(
            "structura.spreadsheet_intelligence.load_workbook",
            wraps=original_load_workbook,
        ) as loader:
            result = await inspect_spreadsheet(
                session, "/task", "design.xlsm"
            )

        self.assertTrue(result["success"])
        self.assertEqual(result["format"], "xlsm")
        self.assertEqual(loader.call_count, 2)

        for call in loader.call_args_list:
            self.assertFalse(call.kwargs["keep_vba"])
            self.assertFalse(call.kwargs["keep_links"])

    async def test_first_workbook_is_closed_if_second_load_fails(self):
        from unittest.mock import MagicMock, patch

        session = FakeSession(make_workbook())
        first_book = MagicMock()

        with patch(
            "structura.spreadsheet_intelligence.load_workbook",
            side_effect=[
                first_book,
                ValueError("simulated second-load failure"),
            ],
        ):
            result = await inspect_spreadsheet(
                session, "/task", "design.xlsx"
            )

        self.assertFalse(result["success"])
        self.assertEqual(result["status"], "invalid_workbook")
        first_book.close.assert_called_once()

if __name__ == "__main__":
    unittest.main()
