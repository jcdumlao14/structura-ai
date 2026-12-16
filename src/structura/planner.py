"""Deterministic, dependency-aware engineering task planning."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
from typing import Any


VALID_STEP_STATUSES = {
    "pending",
    "in_progress",
    "completed",
    "blocked",
    "review_required",
}


@dataclass
class TaskStep:
    """One traceable step in an engineering task plan."""

    step_id: str
    description: str
    required_inputs: tuple[str, ...] = ()
    expected_deliverables: tuple[str, ...] = ()
    dependencies: tuple[str, ...] = ()
    status: str = "pending"
    notes: str = ""


@dataclass
class TaskPlanner:
    """Manage an auditable engineering plan and its execution state."""

    task_id: str
    title: str
    steps: dict[str, TaskStep] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not isinstance(self.task_id, str) or not self.task_id.strip():
            raise ValueError("task_id must be non-empty text")
        if not isinstance(self.title, str) or not self.title.strip():
            raise ValueError("title must be non-empty text")
        if not isinstance(self.steps, dict):
            raise TypeError("steps must be a dictionary")
        self.task_id = self.task_id.strip()
        self.title = self.title.strip()

    @staticmethod
    def _text_tuple(values: Any, field_name: str) -> tuple[str, ...]:
        if isinstance(values, (str, bytes)):
            raise TypeError(f"{field_name} must be a collection of strings")
        try:
            result = tuple(values)
        except TypeError as exc:
            raise TypeError(
                f"{field_name} must be a collection of strings"
            ) from exc
        if any(not isinstance(item, str) or not item.strip() for item in result):
            raise ValueError(f"{field_name} entries must be non-empty strings")
        normalized = tuple(item.strip() for item in result)
        if len(set(normalized)) != len(normalized):
            raise ValueError(f"{field_name} cannot contain duplicates")
        return normalized

    def add_step(
        self,
        step_id: str,
        description: str,
        required_inputs: tuple[str, ...] = (),
        expected_deliverables: tuple[str, ...] = (),
        dependencies: tuple[str, ...] = (),
    ) -> TaskStep:
        """Add a step. Dependencies may refer to steps added later."""
        if not isinstance(step_id, str) or not step_id.strip():
            raise ValueError("step_id must be non-empty text")
        if not isinstance(description, str) or not description.strip():
            raise ValueError("description must be non-empty text")

        step_id = step_id.strip()
        if step_id in self.steps:
            raise ValueError(f"Duplicate step ID: {step_id}")

        inputs = self._text_tuple(required_inputs, "required_inputs")
        deliverables = self._text_tuple(
            expected_deliverables, "expected_deliverables"
        )
        deps = self._text_tuple(dependencies, "dependencies")

        if step_id in deps:
            raise ValueError("A step cannot depend on itself")

        step = TaskStep(
            step_id=step_id,
            description=description.strip(),
            required_inputs=inputs,
            expected_deliverables=deliverables,
            dependencies=deps,
        )
        self.steps[step_id] = step
        return step

    def validate(self) -> list[str]:
        """Return plan-structure errors without assuming fields are well-formed."""
        errors: list[str] = []

        if not isinstance(self.steps, dict):
            return ["steps must be a dictionary"]

        for key, step in self.steps.items():
            if not isinstance(key, str) or not key.strip():
                errors.append(f"{key!r}: dictionary key must be non-empty text")
                continue

            if not isinstance(step, TaskStep):
                errors.append(f"{key}: entry must be a TaskStep")
                continue

            if not isinstance(step.step_id, str) or not step.step_id.strip():
                errors.append(f"{key}: step ID must be non-empty text")
            elif key != step.step_id:
                errors.append(f"{key}: step ID does not match dictionary key")

            if not isinstance(step.description, str) or not step.description.strip():
                errors.append(f"{key}: description must be non-empty text")

            if not isinstance(step.status, str) or step.status not in VALID_STEP_STATUSES:
                errors.append(f"{key}: invalid status {step.status!r}")

            if not isinstance(step.notes, str):
                errors.append(f"{key}: notes must be text")

            for field_name in (
                "required_inputs",
                "expected_deliverables",
                "dependencies",
            ):
                values = getattr(step, field_name)
                if not isinstance(values, tuple):
                    errors.append(f"{key}: {field_name} must be a tuple")
                    continue

                if any(
                    not isinstance(item, str) or not item.strip()
                    for item in values
                ):
                    errors.append(
                        f"{key}: {field_name} entries must be non-empty strings"
                    )
                    continue

                normalized = tuple(item.strip() for item in values)
                if len(set(normalized)) != len(normalized):
                    errors.append(f"{key}: duplicate {field_name}")

            if isinstance(step.dependencies, tuple):
                for dependency in step.dependencies:
                    if not isinstance(dependency, str) or not dependency.strip():
                        continue
                    if dependency not in self.steps:
                        errors.append(
                            f"{key}: missing dependency {dependency}"
                        )

        # Detect cycles only through structurally usable dependency entries.
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(step_id: str) -> None:
            if step_id in visited or step_id not in self.steps:
                return
            if step_id in visiting:
                errors.append(f"Circular dependency detected at {step_id}")
                return

            step = self.steps[step_id]
            if not isinstance(step, TaskStep):
                return

            visiting.add(step_id)

            if isinstance(step.dependencies, tuple):
                for dependency in step.dependencies:
                    if (
                        isinstance(dependency, str)
                        and dependency in self.steps
                        and isinstance(self.steps[dependency], TaskStep)
                    ):
                        visit(dependency)

            visiting.remove(step_id)
            visited.add(step_id)

        for step_id in self.steps:
            if isinstance(step_id, str) and step_id.strip():
                visit(step_id)

        return errors

    def _require_valid(self) -> None:
        errors = self.validate()
        if errors:
            raise ValueError("Invalid task plan: " + "; ".join(errors))

    def get_step(self, step_id: str) -> TaskStep:
        try:
            return self.steps[step_id]
        except KeyError as exc:
            raise KeyError(f"Unknown step ID: {step_id}") from exc

    def ready_steps(self) -> list[TaskStep]:
        """Return pending steps whose dependencies are all completed."""
        self._require_valid()
        return [
            step
            for step in self.steps.values()
            if step.status == "pending"
            and all(
                self.steps[dependency].status == "completed"
                for dependency in step.dependencies
            )
        ]

    def start_step(self, step_id: str) -> TaskStep:
        """Start a pending step only after all dependencies are completed."""
        self._require_valid()
        step = self.get_step(step_id)

        if step.status != "pending":
            raise ValueError(
                f"Cannot start {step_id}: status is {step.status}"
            )

        unfinished = [
            dependency
            for dependency in step.dependencies
            if self.steps[dependency].status != "completed"
        ]
        if unfinished:
            raise ValueError(
                f"Cannot start {step_id}: unfinished dependencies: "
                + ", ".join(unfinished)
            )

        step.status = "in_progress"
        return step

    def complete_step(self, step_id: str, notes: str = "") -> TaskStep:
        """Mark an in-progress step completed."""
        if not isinstance(notes, str):
            raise TypeError("notes must be text")
        step = self.get_step(step_id)
        if step.status != "in_progress":
            raise ValueError(
                f"Cannot complete {step_id}: status is {step.status}"
            )
        step.status = "completed"
        if notes.strip():
            step.notes = notes.strip()
        return step

    def block_step(self, step_id: str, reason: str) -> TaskStep:
        """Mark a pending or in-progress step as blocked."""
        return self._set_review_state(step_id, reason, "blocked")

    def require_review(self, step_id: str, reason: str) -> TaskStep:
        """Mark a pending or in-progress step for human review."""
        return self._set_review_state(step_id, reason, "review_required")

    def _set_review_state(
        self, step_id: str, reason: str, status: str
    ) -> TaskStep:
        step = self.get_step(step_id)
        if step.status not in {"pending", "in_progress"}:
            raise ValueError(
                f"Cannot change {step_id}: status is {step.status}"
            )
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("A non-empty reason is required")
        step.status = status
        step.notes = reason.strip()
        return step

    def reset_step(self, step_id: str, reason: str) -> TaskStep:
        """Return a blocked or review-required step to pending."""
        step = self.get_step(step_id)
        if step.status not in {"blocked", "review_required"}:
            raise ValueError(
                f"Cannot reset {step_id}: status is {step.status}"
            )
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError("A non-empty reset reason is required")
        step.status = "pending"
        step.notes = reason.strip()
        return step

    def summary(self) -> dict[str, Any]:
        """Summarize a plan safely, including when its structure is invalid."""
        counts = {status: 0 for status in sorted(VALID_STEP_STATUSES)}

        for step in self.steps.values():
            if isinstance(step, TaskStep):
                if isinstance(step.status, str) and step.status in counts:
                    counts[step.status] += 1

        errors = self.validate()
        ready_ids: list[str] = []

        if not errors:
            ready_ids = [
                step.step_id
                for step in self.ready_steps()
            ]

        return {
            "task_id": self.task_id,
            "title": self.title,
            "total_steps": len(self.steps),
            "status_counts": counts,
            "ready_step_ids": ready_ids,
            "valid": not errors,
            "validation_errors": errors,
        }

    def to_dict(self) -> dict[str, Any]:
        self._require_valid()
        return {
            "task_id": self.task_id,
            "title": self.title,
            "steps": {
                step_id: {
                    **asdict(step),
                    "required_inputs": list(step.required_inputs),
                    "expected_deliverables": list(step.expected_deliverables),
                    "dependencies": list(step.dependencies),
                }
                for step_id, step in self.steps.items()
            },
        }

    def export(self, path: str | Path) -> None:
        """Atomically export a validated plan as JSON."""
        payload = self.to_dict()
        destination = Path(path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_name(destination.name + ".tmp")
        try:
            temporary.write_text(
                json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False),
                encoding="utf-8",
            )
            temporary.replace(destination)
        finally:
            if temporary.exists():
                temporary.unlink()

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "TaskPlanner":
        if not isinstance(payload, dict):
            raise TypeError("Plan payload must be a JSON object")
        if set(payload) != {"task_id", "title", "steps"}:
            raise ValueError("Plan payload has missing or unexpected fields")
        raw_steps = payload["steps"]
        if not isinstance(raw_steps, dict):
            raise TypeError("steps must be a JSON object")

        planner = cls(payload["task_id"], payload["title"])
        for step_id, raw in raw_steps.items():
            if not isinstance(raw, dict):
                raise TypeError(f"{step_id}: step must be a JSON object")
            expected = {
                "step_id", "description", "required_inputs",
                "expected_deliverables", "dependencies", "status", "notes",
            }
            if set(raw) != expected:
                raise ValueError(f"{step_id}: invalid step fields")
            if not isinstance(step_id, str) or raw["step_id"] != step_id:
                raise ValueError(
                    f"{step_id}: step ID does not match dictionary key"
                )

            step = planner.add_step(
                step_id=raw["step_id"],
                description=raw["description"],
                required_inputs=raw["required_inputs"],
                expected_deliverables=raw["expected_deliverables"],
                dependencies=raw["dependencies"],
            )
            if (
                not isinstance(raw["status"], str)
                or raw["status"] not in VALID_STEP_STATUSES
            ):
                raise ValueError(f"{step_id}: invalid status")
            if not isinstance(raw["notes"], str):
                raise TypeError(f"{step_id}: notes must be text")
            step.status = raw["status"]
            step.notes = raw["notes"]

        planner._require_valid()
        return planner

    @classmethod
    def load(cls, path: str | Path) -> "TaskPlanner":
        """Load and validate a previously exported JSON plan."""
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls.from_dict(payload)
