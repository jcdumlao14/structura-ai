
"""Tool integration layer for STRUCTURA AI.

Provides deterministic engineering tools to the existing Google agent.
The module does not execute shell commands or access the task filesystem.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any

from structura.evidence import EvidenceLedger, EvidenceRecord
from structura.unit_guard import UnitGuard
from structura.verifier import EngineeringVerifier
from structura.recovery import RecoveryController
from structura.planner import TaskPlanner


def _tool(
    name: str,
    tool_description: str,
    required: list[str],
    **properties: Any,
) -> dict[str, Any]:
    """Build an OpenAI-compatible function tool definition."""
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": tool_description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required,
            },
        },
    }


def _json_result(data: Any) -> str:
    """Serialize a tool result without permitting NaN or Infinity."""
    return json.dumps(data, ensure_ascii=False, allow_nan=False, default=str)


def build_structura_tools() -> list[dict[str, Any]]:
    """Return the STRUCTURA tools in OpenAI function-tool format."""

    return [
        _tool(
            "record_evidence",
            (
                "Record traceable engineering evidence from a task file. "
                "Include the source file, location such as page or sheet, "
                "claim, and optional value and unit. Do not invent sources."
            ),
            ["evidence_id", "source_file", "location", "claim"],
            evidence_id={"type": "string"},
            source_file={"type": "string"},
            location={"type": "string"},
            claim={"type": "string"},
            value={},
            unit={"type": "string"},
            calculation_method={"type": "string"},
            metadata={"type": "object"},
        ),
        _tool(
            "convert_units",
            (
                "Convert a numerical quantity between supported engineering "
                "units. Rejects incompatible dimensions and invalid values."
            ),
            ["value", "source_unit", "target_unit"],
            value={"type": "number"},
            source_unit={"type": "string"},
            target_unit={"type": "string"},
        ),
        _tool(
            "verify_numeric",
            (
                "Independently compare an expected engineering value with an "
                "actual value. Supports unit conversion and absolute plus "
                "relative tolerances. Numerical consistency is not proof of "
                "engineering-code compliance or design safety."
            ),
            ["expected", "actual", "unit"],
            expected={"type": "number"},
            actual={"type": "number"},
            unit={"type": "string"},
            actual_unit={"type": "string"},
            absolute_tolerance={"type": "number"},
            relative_tolerance={"type": "number"},
            check_id={"type": "string"},
            evidence_id={"type": "string"},
        ),
        _tool(
            "structura_status",
            (
                "Summarize the current task's evidence records, numerical "
                "verification results, recovery history, and task plan."
            ),
            [],
        ),
        _tool(
            "initialize_task_plan",
            "Initialize the current engineering task plan. Only one plan is allowed per toolbox.",
            ["task_id", "title"],
            task_id={"type": "string"},
            title={"type": "string"},
        ),
        _tool(
            "add_task_step",
            (
                "Add a planning step with its required inputs, expected "
                "deliverables, and dependency step IDs. Dependencies may "
                "refer to steps added later."
            ),
            ["step_id", "description"],
            step_id={"type": "string"},
            description={"type": "string"},
            required_inputs={
                "type": "array",
                "items": {"type": "string"},
            },
            expected_deliverables={
                "type": "array",
                "items": {"type": "string"},
            },
            dependencies={
                "type": "array",
                "items": {"type": "string"},
            },
        ),
        _tool(
            "get_task_plan",
            "Inspect the current task plan, step states, validation issues, and ready steps.",
            [],
        ),
        _tool(
            "start_task_step",
            "Start a pending step only when its dependencies are completed and the plan is valid.",
            ["step_id"],
            step_id={"type": "string"},
        ),
        _tool(
            "complete_task_step",
            "Mark an in-progress planning step completed and optionally record notes.",
            ["step_id"],
            step_id={"type": "string"},
            notes={"type": "string"},
        ),
        _tool(
            "block_task_step",
            "Mark a pending or in-progress step as blocked and record the reason.",
            ["step_id", "reason"],
            step_id={"type": "string"},
            reason={"type": "string"},
        ),
        _tool(
            "require_task_step_review",
            "Escalate a pending or in-progress step for human review with a reason.",
            ["step_id", "reason"],
            step_id={"type": "string"},
            reason={"type": "string"},
        ),
        _tool(
            "reset_task_step",
            "Reset a blocked or review-required step to pending with a recorded reason.",
            ["step_id", "reason"],
            step_id={"type": "string"},
            reason={"type": "string"},
        ),
    ]


class StructuraToolbox:
    """Task-scoped handlers for STRUCTURA's deterministic tools."""

    def __init__(
        self,
        ledger: EvidenceLedger | None = None,
        unit_guard: UnitGuard | None = None,
        verifier: EngineeringVerifier | None = None,
        recovery: RecoveryController | None = None,
        planner: TaskPlanner | None = None,
    ) -> None:
        self.ledger = ledger if ledger is not None else EvidenceLedger()
        self.unit_guard = unit_guard if unit_guard is not None else UnitGuard()
        self.verifier = (
            verifier if verifier is not None
            else EngineeringVerifier(self.ledger)
        )
        self.recovery = (
            recovery if recovery is not None
            else RecoveryController()
        )
        self.planner = planner

    def _require_planner(self) -> TaskPlanner:
        """Return the initialized task planner."""
        if self.planner is None:
            raise ValueError(
                "No task plan has been initialized. "
                "Call initialize_task_plan first."
            )
        return self.planner

    def _planner_status(self) -> dict[str, Any]:
        """Build a safe planner status, including incomplete-plan diagnostics."""
        if self.planner is None:
            return {
                "initialized": False,
                "valid": False,
                "message": "No task plan has been initialized.",
            }

        issues = self.planner.validate()
        return {
            "initialized": True,
            "valid": not issues,
            "task_id": self.planner.task_id,
            "title": self.planner.title,
            "total_steps": len(self.planner.steps),
            "validation_issues": [str(issue) for issue in issues],
            "steps": {
                step_id: asdict(step)
                for step_id, step in self.planner.steps.items()
            },
        }

    def initialize_task_plan(self, task_id: str, title: str) -> str:
        """Initialize one plan for the current task."""
        if self.planner is not None:
            raise ValueError(
                "A task plan already exists. It cannot be replaced."
            )

        self.planner = TaskPlanner(task_id=task_id, title=title)
        return _json_result({
            "success": True,
            "plan": self._planner_status(),
        })

    def add_task_step(
        self,
        step_id: str,
        description: str,
        required_inputs: list[str] | None = None,
        expected_deliverables: list[str] | None = None,
        dependencies: list[str] | None = None,
    ) -> str:
        """Add a step without requiring future dependencies to exist yet."""
        planner = self._require_planner()
        step = planner.add_step(
            step_id=step_id,
            description=description,
            required_inputs=required_inputs or (),
            expected_deliverables=expected_deliverables or (),
            dependencies=dependencies or (),
        )
        issues = planner.validate()

        return _json_result({
            "success": True,
            "step": asdict(step),
            "plan_valid": not issues,
            "validation_issues": [str(issue) for issue in issues],
            "message": (
                "Step added."
                if not issues
                else "Step added, but the plan still has validation issues."
            ),
        })

    def get_task_plan(self) -> str:
        """Inspect the plan without assuming it is already valid."""
        return _json_result(self._planner_status())

    def start_task_step(self, step_id: str) -> str:
        """Start a dependency-ready step."""
        step = self._require_planner().start_step(step_id)
        return _json_result({
            "success": True,
            "step": asdict(step),
        })

    def complete_task_step(
        self,
        step_id: str,
        notes: str = "",
    ) -> str:
        """Complete an in-progress step."""
        step = self._require_planner().complete_step(step_id, notes)
        return _json_result({
            "success": True,
            "step": asdict(step),
        })

    def block_task_step(self, step_id: str, reason: str) -> str:
        """Record a blocked step."""
        step = self._require_planner().block_step(step_id, reason)
        return _json_result({
            "success": True,
            "step": asdict(step),
        })

    def require_task_step_review(
        self,
        step_id: str,
        reason: str,
    ) -> str:
        """Escalate a step for human review."""
        step = self._require_planner().require_review(step_id, reason)
        return _json_result({
            "success": True,
            "step": asdict(step),
        })

    def reset_task_step(self, step_id: str, reason: str) -> str:
        """Reset a blocked or review-required step."""
        step = self._require_planner().reset_step(step_id, reason)
        return _json_result({
            "success": True,
            "step": asdict(step),
        })

    def record_evidence(
        self,
        evidence_id: str,
        source_file: str,
        location: str,
        claim: str,
        value: Any = None,
        unit: str | None = None,
        calculation_method: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Add one evidence record to the task's ledger."""

        if metadata is not None and not isinstance(metadata, dict):
            raise ValueError("metadata must be a JSON object")

        record = EvidenceRecord(
            evidence_id=evidence_id,
            source_file=source_file,
            location=location,
            claim=claim,
            value=value,
            unit=unit,
            calculation_method=calculation_method,
            metadata=metadata or {},
        )

        # Validate JSON compatibility before modifying the ledger.
        _json_result(asdict(record))

        self.ledger.add(record)

        return _json_result({
            "success": True,
            "evidence_id": evidence_id,
            "source_file": source_file,
            "verification_status": record.verification_status,
            "message": "Evidence recorded. It has not been independently verified.",
        })

    def convert_units(
        self,
        value: float,
        source_unit: str,
        target_unit: str,
    ) -> str:
        """Perform a deterministic unit conversion."""

        converted = self.unit_guard.convert(
            value,
            source_unit,
            target_unit,
        )

        return _json_result({
            "success": True,
            "input_value": value,
            "source_unit": source_unit,
            "converted_value": converted,
            "target_unit": target_unit,
        })

    def verify_numeric(
        self,
        expected: float,
        actual: float,
        unit: str,
        actual_unit: str | None = None,
        absolute_tolerance: float = 1e-9,
        relative_tolerance: float = 1e-6,
        check_id: str = "numeric-check",
        evidence_id: str | None = None,
    ) -> str:
        """Run an independent numerical consistency check."""

        result = self.verifier.check_numeric(
            expected=expected,
            actual=actual,
            unit=unit,
            actual_unit=actual_unit,
            absolute_tolerance=absolute_tolerance,
            relative_tolerance=relative_tolerance,
            check_id=check_id,
            evidence_id=evidence_id,
        )

        return _json_result({
            "success": True,
            "verification": asdict(result),
            "important_note": (
                "A passed numerical check does not establish engineering "
                "code compliance or professional approval."
            ),
        })

    def structura_status(self) -> str:
        """Return a compact summary of the current task's STRUCTURA state."""

        validation_issues: list[str] = []

        try:
            validation = self.ledger.validate()

            if isinstance(validation, (list, tuple)):
                validation_issues = [str(item) for item in validation]
            elif validation is False:
                validation_issues = ["Evidence ledger validation failed"]

        except (TypeError, ValueError, RuntimeError) as exc:
            validation_issues = [str(exc)]

        return _json_result({
            "evidence": {
                "count": len(self.ledger),
                "valid": not validation_issues,
                "issues": validation_issues,
            },
            "verification": self.verifier.summary(),
            "recovery": self.recovery.summary(),
            "recovery_history_count": len(self.recovery.history),
            "planner": self._planner_status(),
        })

    def dispatch(self, name: str, arguments: dict[str, Any]) -> str:
        """Dispatch one STRUCTURA tool call."""

        handlers = {
            "record_evidence": self.record_evidence,
            "convert_units": self.convert_units,
            "verify_numeric": self.verify_numeric,
            "structura_status": self.structura_status,
            "initialize_task_plan": self.initialize_task_plan,
            "add_task_step": self.add_task_step,
            "get_task_plan": self.get_task_plan,
            "start_task_step": self.start_task_step,
            "complete_task_step": self.complete_task_step,
            "block_task_step": self.block_task_step,
            "require_task_step_review": self.require_task_step_review,
            "reset_task_step": self.reset_task_step,
        }

        handler = handlers.get(name)

        if handler is None:
            return _json_result({
                "success": False,
                "error": f"Unknown STRUCTURA tool: {name}",
            })

        if not isinstance(arguments, dict):
            return _json_result({
                "success": False,
                "error": "Tool arguments must be a JSON object",
            })

        try:
            return handler(**arguments)
        except (TypeError, ValueError, KeyError, RuntimeError) as exc:
            return _json_result({
                "success": False,
                "error": f"{type(exc).__name__}: {exc}",
            })
