"""Bounded, read-only PDF text extraction for evaluator project files."""

import base64
import binascii
import posixpath
from io import BytesIO
from typing import Any

from pypdf import PdfReader


import taskbridge
TOOL_NAME = "extract_pdf_text"
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_PAGES = 20
MAX_CHARS = 30000


def build_pdf_extraction_tool() -> dict[str, Any]:
    """Builds the OpenAI function definition for PDF extraction."""
    return {
        "type": "function",
        "function": {
            "name": TOOL_NAME,
            "description": (
                "Extract text from a PDF in the task project. "
                "Returns bounded page-level text with original page numbers. "
                "Use this for relevant engineering reports, specifications, "
                "calculations, and other PDF documents. Scanned PDFs without "
                "embedded text are reported as requiring OCR."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Relative PDF path inside the task project.",
                    },
                    "start_page": {
                        "type": "integer",
                        "minimum": 1,
                        "default": 1,
                    },
                    "max_pages": {
                        "type": "integer",
                        "minimum": 1,
                        "maximum": MAX_PAGES,
                        "default": 5,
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


def validate_pdf_path(workdir: str, path: str) -> str:
    """Resolves a relative PDF path within the evaluator work directory."""
    if not isinstance(workdir, str) or not workdir.startswith("/"):
        raise ValueError("The evaluator work directory must be absolute.")

    if not isinstance(path, str) or not path.strip():
        raise ValueError("A non-empty relative PDF path is required.")

    if "\0" in path or "\\" in path:
        raise ValueError("Invalid characters in PDF path.")

    if path.startswith("/"):
        raise ValueError("Absolute PDF paths are not permitted.")

    parts = path.split("/")
    if any(part in ("..", "~") for part in parts):
        raise ValueError("PDF path traversal is not permitted.")

    root = posixpath.normpath(workdir)
    target = posixpath.normpath(posixpath.join(root, path))

    try:
        if posixpath.commonpath((root, target)) != root:
            raise ValueError("PDF path must remain inside the task directory.")
    except ValueError:
        raise ValueError("PDF path must remain inside the task directory.")

    if target == root:
        raise ValueError("A PDF file path, not a directory, is required.")

    if not target.lower().endswith(".pdf"):
        raise ValueError("The requested file must have a .pdf extension.")

    return target


def _validate_integer(name: str, value: Any, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer.")

    if not minimum <= value <= maximum:
        raise ValueError(
            f"{name} must be between {minimum} and {maximum}."
        )

    return value


async def extract_pdf_text(
    session: Any,
    workdir: str,
    path: str,
    start_page: int = 1,
    max_pages: int = 5,
    max_chars: int = 12000,
) -> dict[str, Any]:
    """Reads and extracts bounded PDF text from the remote evaluator."""
    start_page = _validate_integer("start_page", start_page, 1, 100000)
    max_pages = _validate_integer("max_pages", max_pages, 1, MAX_PAGES)
    max_chars = _validate_integer("max_chars", max_chars, 1000, MAX_CHARS)

    target = validate_pdf_path(workdir, path)

    try:
        result = await session.read_result(target)
    except taskbridge.Cancelled:
        # Evaluator cancellation must propagate to the agent runtime.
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
            "message": (
                "The PDF exceeds the task bridge's 10 MB single-read limit. "
                "No partial document extraction was attempted."
            ),
        }

    encoded = result.get("content_b64")
    if not isinstance(encoded, str):
        return {
            "success": False,
            "status": "invalid_read_response",
            "source_file": path,
            "message": "The remote file reader did not return file content.",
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
            "message": "The PDF exceeds the configured single-read limit.",
        }

    if not data:
        return {
            "success": False,
            "status": "empty_file",
            "source_file": path,
            "message": "The PDF file is empty.",
        }

    try:
        reader = PdfReader(BytesIO(data), strict=False)
    except Exception as exc:
        return {
            "success": False,
            "status": "invalid_pdf",
            "source_file": path,
            "message": f"PDF parsing failed: {type(exc).__name__}: {exc}",
        }

    if reader.is_encrypted:
        return {
            "success": False,
            "status": "encrypted_pdf",
            "source_file": path,
            "message": "The PDF is encrypted. No password was supplied.",
        }

    try:
        total_pages = len(reader.pages)
    except Exception as exc:
        return {
            "success": False,
            "status": "invalid_pdf",
            "source_file": path,
            "message": f"Could not inspect PDF pages: {type(exc).__name__}: {exc}",
        }

    if total_pages == 0:
        return {
            "success": False,
            "status": "no_pages",
            "source_file": path,
            "total_pages": 0,
            "message": "The PDF contains no pages.",
        }

    if start_page > total_pages:
        return {
            "success": False,
            "status": "page_out_of_range",
            "source_file": path,
            "total_pages": total_pages,
            "requested_start_page": start_page,
            "message": "The requested starting page exceeds the PDF page count.",
        }

    end_page = min(total_pages, start_page + max_pages - 1)
    pages = []
    empty_pages = []
    page_errors = []
    chars_used = 0
    truncated = False

    for page_number in range(start_page, end_page + 1):
        if chars_used >= max_chars:
            truncated = True
            break

        try:
            text = reader.pages[page_number - 1].extract_text() or ""
        except Exception as exc:
            page_errors.append({
                "page": page_number,
                "error": f"{type(exc).__name__}: {exc}",
            })
            continue

        text = text.strip()

        if not text:
            empty_pages.append(page_number)
            continue

        remaining = max_chars - chars_used
        if len(text) > remaining:
            text = text[:remaining]
            truncated = True

        pages.append({
            "page": page_number,
            "text": text,
        })
        chars_used += len(text)

        if truncated:
            break

    if pages:
        status = "partial" if truncated or page_errors else "success"
        success = True
    elif page_errors:
        status = "extraction_error"
        success = False
    else:
        status = "no_extractable_text"
        success = False

    return {
        "success": success,
        "status": status,
        "source_file": path,
        "total_pages": total_pages,
        "requested_start_page": start_page,
        "requested_end_page": end_page,
        "extracted_pages": [item["page"] for item in pages],
        "pages": pages,
        "empty_text_pages": empty_pages,
        "page_errors": page_errors,
        "characters_extracted": chars_used,
        "truncated": truncated,
        "possible_scanned_document": not pages and not page_errors,
        "message": (
            "No embedded text was extracted. The PDF may contain scanned "
            "images and require OCR, or may contain blank pages."
            if not pages and not page_errors
            else "PDF extraction completed with page-level source references."
        ),
    }
