"""Remote completion assessment through the PLE taskbridge protocol."""

from __future__ import annotations

import json
import posixpath
from pathlib import PurePosixPath
from typing import Any

import taskbridge

from structura.completion import CompletionGate, CompletionReport


def build_remote_completion_tool() -> dict[str, Any]:
    """Build the asynchronous remote completion tool definition."""

    return {
        "type": "function",
        "function": {
            "name": "structura_completion_check",
            "description": (
                "Check whether required task deliverables exist and are "
                "non-empty in the evaluator's remote task directory. "
                "Also inspect evidence validation, numerical verification, "
                "recovery history, and task-plan state. Supply every "
                "required deliverable "
                "as a relative path. A complete result does not certify "
                "engineering safety or regulatory compliance."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "required_deliverables": {
                        "type": "array",
                        "items": {"type": "string"},
                        "minItems": 1,
                        "description": (
                            "Relative paths of all deliverables required "
                            "by the task instructions."
                        ),
                    }
                },
                "required": ["required_deliverables"],
            },
        },
    }


def _report(
    status: str,
    checked: list[str],
    issues: list[str],
) -> CompletionReport:
    return CompletionReport(
        status=status,
        complete=status == "complete",
        checked_deliverables=tuple(checked),
        issues=tuple(issues),
    )


def _is_missing_error(error: str) -> bool:
    message = error.lower()
    return any(
        marker in message
        for marker in (
            "no such file",
            "not found",
            "does not exist",
            "enoent",
        )
    )


def _check_task_plan(planner: Any) -> tuple[list[str], list[str]]:
    """Return (incomplete issues, review issues) for an optional task plan.

    A missing plan is allowed. An initialized plan must be valid, contain
    steps, and have every step completed before it can support completion.
    """
    incomplete_issues: list[str] = []
    review_issues: list[str] = []

    if planner is None:
        return incomplete_issues, review_issues

    validate = getattr(planner, "validate", None)
    steps = getattr(planner, "steps", None)

    if not callable(validate) or not isinstance(steps, dict):
        review_issues.append(
            "Task plan cannot be inspected because its structure is invalid."
        )
        return incomplete_issues, review_issues

    try:
        validation_errors = validate()
    except Exception as exc:
        review_issues.append(
            "Task plan validation failed: "
            f"{type(exc).__name__}: {exc}"
        )
        return incomplete_issues, review_issues

    if not isinstance(validation_errors, (list, tuple)):
        review_issues.append(
            "Task plan validation returned an unexpected result."
        )
        return incomplete_issues, review_issues

    if validation_errors:
        review_issues.append(
            "Task plan is invalid: "
            + "; ".join(str(error) for error in validation_errors)
        )
        return incomplete_issues, review_issues

    if not steps:
        review_issues.append(
            "Task plan has been initialized but contains no steps."
        )
        return incomplete_issues, review_issues

    for step_id, step in steps.items():
        status = getattr(step, "status", None)

        if status in {"pending", "in_progress"}:
            incomplete_issues.append(
                f"Task plan step is not completed: {step_id} ({status})."
            )
        elif status in {"blocked", "review_required"}:
            review_issues.append(
                f"Task plan step requires attention: {step_id} ({status})."
            )
        elif status != "completed":
            review_issues.append(
                f"Task plan step has an unsupported status: {step_id}."
            )

    return incomplete_issues, review_issues


async def assess_remote_completion(
    session: Any,
    workdir: str,
    required_deliverables: Any,
    toolbox: Any,
) -> str:
    """Assess deliverables through the evaluator's read_result protocol.

    Paths are restricted to relative paths within the task work directory.
    File contents are not downloaded; only evaluator metadata is inspected.
    """

    checked: list[str] = []
    deliverable_issues: list[str] = []
    inspection_issues: list[str] = []

    if not isinstance(required_deliverables, list):
        required_deliverables = []

    if not required_deliverables:
        deliverable_issues.append(
            "No required deliverables were supplied; completion "
            "cannot be established."
        )

    base = posixpath.normpath(workdir or "/")

    for raw_path in required_deliverables:
        if not isinstance(raw_path, str) or not raw_path.strip():
            deliverable_issues.append(
                "Invalid required deliverable path: path must be "
                "a non-empty string."
            )
            continue

        relative = PurePosixPath(raw_path)

        if (
            relative.is_absolute()
            or ".." in relative.parts
            or raw_path.startswith("~")
            or "\x00" in raw_path
        ):
            deliverable_issues.append(
                f"Unsafe deliverable path: {raw_path}"
            )
            continue

        target = posixpath.normpath(
            posixpath.join(base, raw_path)
        )

        try:
            if posixpath.commonpath([base, target]) != base:
                deliverable_issues.append(
                    f"Unsafe deliverable path: {raw_path}"
                )
                continue
        except ValueError:
            deliverable_issues.append(
                f"Unsafe deliverable path: {raw_path}"
            )
            continue

        try:
            result = await session.read_result(target)
        except taskbridge.Cancelled:
            raise
        except Exception as exc:
            inspection_issues.append(
                f"Unable to inspect deliverable {raw_path}: "
                f"{type(exc).__name__}: {exc}"
            )
            continue

        if not isinstance(result, dict):
            inspection_issues.append(
                f"Unexpected filesystem response for {raw_path}."
            )
            continue

        if not result.get("ok"):
            error = str(result.get("error", "Unknown filesystem error"))

            if _is_missing_error(error):
                deliverable_issues.append(
                    f"Missing deliverable: {raw_path}"
                )
            else:
                inspection_issues.append(
                    f"Unable to inspect deliverable {raw_path}: {error}"
                )
            continue

        size = result.get("size")

        if isinstance(size, bool) or not isinstance(size, int) or size < 0:
            inspection_issues.append(
                f"Invalid file-size metadata for {raw_path}."
            )
            continue

        if size == 0:
            deliverable_issues.append(
                f"Empty deliverable: {raw_path}"
            )
            continue

        checked.append(raw_path)

    evidence_issues = CompletionGate._check_evidence(
        toolbox.ledger
    )

    verification_issues = CompletionGate._check_verification(
        toolbox.verifier.results
    )

    recovery_issues = CompletionGate._check_recovery(
        toolbox.recovery.history
    )

    plan_incomplete_issues, plan_review_issues = _check_task_plan(
        getattr(toolbox, "planner", None)
    )

    issues = (
        deliverable_issues
        + plan_incomplete_issues
        + inspection_issues
        + evidence_issues
        + verification_issues
        + recovery_issues
        + plan_review_issues
    )

    if deliverable_issues:
        status = "incomplete"
    elif plan_review_issues:
        status = "review_required"
    elif plan_incomplete_issues:
        status = "incomplete"
    elif issues:
        status = "review_required"
    else:
        status = "complete"

    report = _report(status, checked, issues)

    return json.dumps(
        report.to_dict(),
        ensure_ascii=False,
        allow_nan=False,
    )
