"""Read-only engineering project inventory in the evaluator container."""

from __future__ import annotations

import json
import shlex
from typing import Any

TOOL_NAME = "inspect_project"

EXCLUDED_DIRS = {
    ".git", ".hg", ".svn", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", ".venv", "venv",
    "node_modules", ".next", ".tox",
}

CATEGORIES = {
    ".pdf": "pdf",
    ".doc": "document", ".docx": "document",
    ".odt": "document", ".rtf": "document",
    ".xls": "spreadsheet", ".xlsx": "spreadsheet",
    ".xlsm": "spreadsheet", ".ods": "spreadsheet",
    ".csv": "tabular_data", ".tsv": "tabular_data",
    ".txt": "text", ".md": "text", ".rst": "text",
    ".json": "data", ".yaml": "data", ".yml": "data",
    ".xml": "data",
    ".png": "image", ".jpg": "image", ".jpeg": "image",
    ".tif": "image", ".tiff": "image", ".bmp": "image",
    ".webp": "image", ".gif": "image",
    ".dwg": "cad", ".dxf": "cad", ".dgn": "cad",
    ".ifc": "bim", ".rvt": "bim", ".rfa": "bim",
    ".step": "cad", ".stp": "cad", ".iges": "cad",
    ".igs": "cad", ".stl": "cad", ".obj": "cad",
    ".py": "source_code", ".ipynb": "notebook",
    ".js": "source_code", ".ts": "source_code",
    ".cpp": "source_code", ".c": "source_code",
    ".h": "source_code", ".java": "source_code",
    ".m": "source_code", ".mat": "engineering_data",
    ".inp": "engineering_data", ".sdb": "engineering_data",
    ".dat": "engineering_data",
}


def build_project_inspector_tool() -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": TOOL_NAME,
            "description": (
                "Perform a bounded, read-only inventory of the current "
                "engineering task folder. Report relative file paths, sizes, "
                "extensions, categories, directories, and warnings. "
                "Do not read or modify file contents."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "max_files": {
                        "type": "integer",
                        "description": "Maximum files to report (1 to 1000).",
                    },
                    "max_depth": {
                        "type": "integer",
                        "description": "Maximum directory depth (0 to 20).",
                    },
                },
                "required": [],
            },
        },
    }


def validate_limit(value: Any, name: str, minimum: int, maximum: int):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer.")
    if not minimum <= value <= maximum:
        raise ValueError(
            f"{name} must be between {minimum} and {maximum}."
        )
    return value


async def inspect_project_inventory(
    session: Any,
    max_files: int = 500,
    max_depth: int = 8,
) -> dict[str, Any]:

    max_files = validate_limit(max_files, "max_files", 1, 1000)
    max_depth = validate_limit(max_depth, "max_depth", 0, 20)

    root = getattr(session, "workdir", None)

    if not isinstance(root, str) or not root.startswith("/"):
        raise ValueError("Invalid evaluator work directory.")

    # This script executes inside the evaluator's Linux container.
    remote_script = r"""
import os
import stat
import json

ROOT = ROOT_VALUE
MAX_FILES = MAX_FILES_VALUE
MAX_DEPTH = MAX_DEPTH_VALUE
EXCLUDED = EXCLUDED_VALUE
CATEGORIES = CATEGORIES_VALUE

result = {
    "success": True,
    "root": ROOT,
    "files": [],
    "directories_scanned": 0,
    "files_scanned": 0,
    "categories": {},
    "warnings": [],
    "truncated": False,
}

if not os.path.isdir(ROOT):
    print(json.dumps({
        "success": False,
        "error": "Task directory does not exist.",
        "root": ROOT,
    }))
    raise SystemExit(2)

def on_error(error):
    result["warnings"].append("Directory inspection error: " + str(error))

stop = False

for current, dirs, filenames in os.walk(
    ROOT,
    topdown=True,
    followlinks=False,
    onerror=on_error,
):
    relative_dir = os.path.relpath(current, ROOT)
    depth = 0 if relative_dir == "." else relative_dir.count(os.sep) + 1

    result["directories_scanned"] += 1

    dirs[:] = sorted(
        name for name in dirs
        if name not in EXCLUDED
        and not os.path.islink(os.path.join(current, name))
    )

    if depth >= MAX_DEPTH:
        if dirs:
            result["warnings"].append(
                "Depth limit reached at " + relative_dir
            )
        dirs[:] = []

    for name in sorted(filenames):
        path = os.path.join(current, name)

        try:
            info = os.stat(path, follow_symlinks=False)

            if not stat.S_ISREG(info.st_mode):
                continue

            relative_path = os.path.relpath(path, ROOT)
            extension = os.path.splitext(name)[1].lower()
            category = CATEGORIES.get(extension, "other")

            result["files"].append({
                "path": relative_path,
                "name": name,
                "extension": extension or None,
                "category": category,
                "size_bytes": info.st_size,
            })

            result["files_scanned"] += 1
            result["categories"][category] = (
                result["categories"].get(category, 0) + 1
            )

            if len(result["files"]) >= MAX_FILES:
                result["truncated"] = True
                result["warnings"].append(
                    "File-count limit reached."
                )
                stop = True
                break

        except OSError as error:
            result["warnings"].append(
                "Could not inspect " + name + ": " + str(error)
            )

    if stop:
        break

result["files"].sort(key=lambda item: item["path"].lower())

print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
"""

    replacements = {
        "ROOT_VALUE": json.dumps(root),
        "MAX_FILES_VALUE": str(max_files),
        "MAX_DEPTH_VALUE": str(max_depth),
        "EXCLUDED_VALUE": repr(sorted([
            ".git", ".hg", ".svn", "__pycache__", ".pytest_cache",
            ".mypy_cache", ".ruff_cache", ".venv", "venv",
            "node_modules", ".next", ".tox",
        ])),
        "CATEGORIES_VALUE": repr({
            ".pdf": "pdf",
            ".doc": "document", ".docx": "document",
            ".odt": "document", ".rtf": "document",
            ".xls": "spreadsheet", ".xlsx": "spreadsheet",
            ".xlsm": "spreadsheet", ".ods": "spreadsheet",
            ".csv": "tabular_data", ".tsv": "tabular_data",
            ".txt": "text", ".md": "text", ".rst": "text",
            ".json": "data", ".yaml": "data", ".yml": "data",
            ".xml": "data",
            ".png": "image", ".jpg": "image", ".jpeg": "image",
            ".tif": "image", ".tiff": "image", ".bmp": "image",
            ".webp": "image", ".gif": "image",
            ".dwg": "cad", ".dxf": "cad", ".dgn": "cad",
            ".ifc": "bim", ".rvt": "bim", ".rfa": "bim",
            ".step": "cad", ".stp": "cad", ".iges": "cad",
            ".igs": "cad", ".stl": "cad", ".obj": "cad",
            ".py": "source_code", ".ipynb": "notebook",
            ".js": "source_code", ".ts": "source_code",
            ".cpp": "source_code", ".c": "source_code",
            ".h": "source_code", ".java": "source_code",
        }),
    }

    for key, value in replacements.items():
        remote_script = remote_script.replace(key, value)

    command = "python3 -c " + shlex.quote(remote_script)

    response = await session.exec(command, timeout_sec=30)

    if response.get("timed_out"):
        raise RuntimeError("Project inventory timed out.")

    if response.get("truncated"):
        raise RuntimeError("Evaluator truncated inventory output.")

    if response.get("exit_code") != 0:
        raise RuntimeError(
            "Inventory command failed: "
            + str(response.get("output", "No output"))
        )

    output = response.get("output", "")

    if not isinstance(output, str) or not output.strip():
        raise RuntimeError("Empty inventory response.")

    try:
        inventory = json.loads(output)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Invalid inventory JSON.") from exc

    if not isinstance(inventory, dict) or not inventory.get("success"):
        raise RuntimeError(
            str(inventory.get("error", "Inventory failed."))
        )

    return inventory
