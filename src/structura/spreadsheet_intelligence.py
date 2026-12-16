"""Bounded, read-only spreadsheet inspection for engineering tasks."""

from __future__ import annotations

import base64
import binascii
from datetime import date, datetime, time
from io import BytesIO
import posixpath
from typing import Any

import taskbridge
from openpyxl import load_workbook

TOOL_NAME = "inspect_spreadsheet"
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_SHEETS = 10
MAX_CELLS = 500
MAX_CHARS = 30000
MAX_ROWS_PER_SHEET = 200
MAX_COLUMNS_PER_SHEET = 30


def build_spreadsheet_inspection_tool() -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": TOOL_NAME,
            "description": (
                "Inspect an XLSX or XLSM engineering workbook without "
                "modifying it or executing macros. Returns bounded sheet "
                "metadata, cell values, formulas, cached formula values, "
                "and exact cell provenance. Formula results are not "
                "independently verified calculations."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative XLSX or XLSM path inside the task project.",
                    },
                    "max_cells": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": MAX_CELLS,
                        "default": 300,
                    },
                    "max_sheets": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": MAX_SHEETS,
                        "default": 10,
                    },
                    "max_chars": {
                        "type": "integer",
                        "minimum": 1000,
                        "maximum": MAX_CHARS,
                        "default": 12000,
                    },
                },
                "required": ["path"],
                "additionalProperties": False,
            },
        },
    }


def validate_spreadsheet_path(workdir: str, path: str) -> str:
    if not isinstance(workdir, str) or not workdir.startswith("/"):
        raise ValueError("The evaluator work directory must be absolute.")

    if not isinstance(path, str) or not path.strip():
        raise ValueError("A non-empty relative spreadsheet path is required.")

    if "\0" in path or "\\" in path:
        raise ValueError("Invalid characters in spreadsheet path.")

    if path.startswith("/"):
        raise ValueError("Absolute spreadsheet paths are not permitted.")

    if any(part in ("..", "~") for part in path.split("/")):
        raise ValueError("Spreadsheet path traversal is not permitted.")

    root = posixpath.normpath(workdir)
    target = posixpath.normpath(posixpath.join(root, path))

    try:
        if posixpath.commonpath((root, target)) != root:
            raise ValueError("Spreadsheet path must remain inside the task directory.")
    except ValueError:
        raise ValueError("Spreadsheet path must remain inside the task directory.")

    if target == root:
        raise ValueError("A spreadsheet file path, not a directory, is required.")

    if not target.lower().endswith((".xlsx", ".xlsm")):
        raise ValueError("Only .xlsx and .xlsm workbooks are supported.")

    return target


def _validate_integer(name: str, value: Any, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer.")
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}.")
    return value


def _json_value(value: Any) -> Any:
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


async def inspect_spreadsheet(
    session: Any,
    workdir: str,
    path: str,
    max_cells: int = 300,
    max_sheets: int = 10,
    max_chars: int = 12000,
) -> dict[str, Any]:
    max_cells = _validate_integer("max_cells", max_cells, 1, MAX_CELLS)
    max_sheets = _validate_integer("max_sheets", max_sheets, 1, MAX_SHEETS)
    max_chars = _validate_integer("max_chars", max_chars, 1000, MAX_CHARS)
    target = validate_spreadsheet_path(workdir, path)

    try:
        result = await session.read_result(target)
    except taskbridge.Cancelled:
        raise
    except Exception as exc:
        return {
            "success": False,
            "status": "read_error",
            "source_file": path,
            "message": f"Remote file read failed: {type(exc).__name__}: {exc}",
        }

    if not isinstance(result, dict):
        return {
            "success": False,
            "status": "invalid_read_response",
            "source_file": path,
            "message": "The remote file reader returned an invalid response.",
        }

    if not result.get("ok"):
        return {
            "success": False,
            "status": "read_error",
            "source_file": path,
            "message": str(result.get("error", "Remote file read failed.")),
        }

    if result.get("truncated"):
        return {
            "success": False,
            "status": "file_too_large",
            "source_file": path,
            "size_bytes": result.get("size"),
            "read_limit_bytes": MAX_FILE_BYTES,
            "message": "The workbook exceeds the 10 MB single-read limit.",
        }

    encoded = result.get("content_b64")
    if not isinstance(encoded, str):
        return {
            "success": False,
            "status": "invalid_read_response",
            "source_file": path,
            "message": "The remote reader did not return file content.",
        }

    try:
        data = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        return {
            "success": False,
            "status": "invalid_file_data",
            "source_file": path,
            "message": "The remote file content was not valid base64.",
        }

    if len(data) > MAX_FILE_BYTES:
        return {
            "success": False,
            "status": "file_too_large",
            "source_file": path,
            "size_bytes": len(data),
            "read_limit_bytes": MAX_FILE_BYTES,
            "message": "The workbook exceeds the configured size limit.",
        }

    if not data:
        return {
            "success": False,
            "status": "empty_file",
            "source_file": path,
            "message": "The workbook file is empty.",
        }

    # The inspector is read-only and never executes macros. Retaining VBA
    # project data is unnecessary for formula/value inspection.
    keep_vba = False
    formula_book = None
    value_book = None

    try:
        formula_book = load_workbook(
            BytesIO(data),
            read_only=True,
            data_only=False,
            keep_vba=False,
            keep_links=False,
        )
        value_book = load_workbook(
            BytesIO(data),
            read_only=True,
            data_only=True,
            keep_vba=False,
            keep_links=False,
        )
    except Exception as exc:
        # The second load can fail after the first workbook has opened.
        # Close every workbook that was successfully created.
        for opened_book in (formula_book, value_book):
            if opened_book is not None:
                try:
                    opened_book.close()
                except Exception:
                    pass

        return {
            "success": False,
            "status": "invalid_workbook",
            "source_file": path,
            "message": f"Workbook parsing failed: {type(exc).__name__}: {exc}",
        }

    try:
        sheet_names = formula_book.sheetnames
        selected_names = sheet_names[:max_sheets]
        sheets = []
        warnings = []
        cells_used = 0
        chars_used = 0
        truncated = len(sheet_names) > max_sheets
        stop = False

        for sheet_name in selected_names:
            formula_sheet = formula_book[sheet_name]
            value_sheet = value_book[sheet_name]

            state = formula_sheet.sheet_state
            max_row = formula_sheet.max_row or 0
            max_column = formula_sheet.max_column or 0

            sheet_info = {
                "name": sheet_name,
                "visibility": state,
                "max_row": max_row,
                "max_column": max_column,
                "reported_dimension": formula_sheet.calculate_dimension(),
                "cells": [],
            }

            row_limit = min(max_row, MAX_ROWS_PER_SHEET)
            column_limit = min(max_column, MAX_COLUMNS_PER_SHEET)

            if max_row > row_limit or max_column > column_limit:
                truncated = True
                warnings.append(
                    f"Sheet {sheet_name!r} dimensions exceed per-sheet scan bounds."
                )

            if state == "hidden":
                warnings.append(f"Sheet {sheet_name!r} is hidden.")
            elif state == "veryHidden":
                warnings.append(f"Sheet {sheet_name!r} is very hidden.")

            if row_limit and column_limit:
                formula_rows = formula_sheet.iter_rows(
                    min_row=1, max_row=row_limit,
                    min_col=1, max_col=column_limit,
                )
                value_rows = value_sheet.iter_rows(
                    min_row=1, max_row=row_limit,
                    min_col=1, max_col=column_limit,
                )

                for formula_row, value_row in zip(formula_rows, value_rows):
                    for formula_cell, value_cell in zip(formula_row, value_row):
                        if cells_used >= max_cells:
                            truncated = True
                            stop = True
                            break

                        cells_used += 1
                        raw = formula_cell.value
                        cached = value_cell.value

                        if raw is None and cached is None:
                            continue

                        entry = {"cell": formula_cell.coordinate}

                        if isinstance(raw, str) and raw.startswith("="):
                            entry["formula"] = raw
                            entry["cached_value"] = _json_value(cached)
                            entry["verification_status"] = "unverified"
                            if cached is None:
                                entry["formula_cache_status"] = "missing"
                            else:
                                entry["formula_cache_status"] = "present"
                        else:
                            entry["value"] = _json_value(raw)

                        entry["source_ref"] = (
                            f"{sheet_name}!{formula_cell.coordinate}"
                        )

                        estimated = len(str(entry)) + 2
                        if chars_used + estimated > max_chars:
                            truncated = True
                            stop = True
                            break

                        sheet_info["cells"].append(entry)
                        chars_used += estimated

                    if stop:
                        break

            sheets.append(sheet_info)
            if stop:
                break

        if truncated:
            warnings.append("Extraction limits were reached; workbook inspection is partial.")

        return {
            "success": True,
            "status": "partial" if truncated else "success",
            "source_file": path,
            "format": "xlsm" if path.lower().endswith(".xlsm") else "xlsx",
            "macro_execution": False,
            "total_sheets": len(sheet_names),
            "sheets_returned": len(sheets),
            "sheets": sheets,
            "cells_scanned": cells_used,
            "characters_estimated": chars_used,
            "truncated": truncated,
            "warnings": warnings,
            "formula_policy": (
                "Formulas and cached workbook values are reported separately. "
                "Cached values are not independently recalculated or verified."
            ),
        }
    except Exception as exc:
        return {
            "success": False,
            "status": "inspection_error",
            "source_file": path,
            "message": f"Workbook inspection failed: {type(exc).__name__}: {exc}",
        }
    finally:
        formula_book.close()
        value_book.close()
