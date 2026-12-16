"""Deterministic completion checks for STRUCTURA AI tasks."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping


@dataclass(frozen=True)
class CompletionReport:
    """Outcome of a task completion assessment."""

    status: str
    complete: bool
    checked_deliverables: tuple[str, ...]
    issues: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class CompletionGate:
    """Assess deliverables and unresolved verification or recovery issues.

    This gate checks task completeness. It does not certify engineering
    safety, regulatory compliance, or professional approval.
    """

    VALID_STATUSES = {"complete", "incomplete", "review_required"}

    def __init__(
        self,
        workdir: str | Path,
        required_deliverables: Iterable[str | Path] = (),
    ) -> None:
        self.workdir = Path(workdir).resolve()
        self.required_deliverables = tuple(
            str(path) for path in required_deliverables
        )

        if not self.workdir.exists() or not self.workdir.is_dir():
            raise ValueError("workdir must be an existing directory")

        if any(not path.strip() for path in self.required_deliverables):
            raise ValueError("required deliverable paths cannot be empty")

    @staticmethod
    def _field(item: Any, name: str, default: Any = None) -> Any:
        if isinstance(item, Mapping):
            return item.get(name, default)
        return getattr(item, name, default)

    def _check_deliverables(self) -> tuple[list[str], list[str]]:
        checked: list[str] = []
        issues: list[str] = []

        for relative_path in self.required_deliverables:
            candidate = Path(relative_path)

            if candidate.is_absolute():
                issues.append(
                    f"Unsafe deliverable path (absolute path): {relative_path}"
                )
                continue

            try:
                resolved = (self.workdir / candidate).resolve()
                resolved.relative_to(self.workdir)
            except (OSError, ValueError, RuntimeError):
                issues.append(
                    f"Unsafe deliverable path (outside workdir): {relative_path}"
                )
                continue

            if not resolved.is_file():
                issues.append(f"Missing deliverable: {relative_path}")
                continue

            try:
                if resolved.stat().st_size == 0:
                    issues.append(f"Empty deliverable: {relative_path}")
                    continue
            except OSError:
                issues.append(f"Unable to inspect deliverable: {relative_path}")
                continue

            checked.append(relative_path)

        return checked, issues

    @staticmethod
    def _check_evidence(ledger: Any | None) -> list[str]:
        if ledger is None:
            return []

        validate = getattr(ledger, "validate", None)
        if not callable(validate):
            return ["Evidence ledger does not provide a validate() method"]

        try:
            errors = validate()
        except Exception as exc:
            return [f"Evidence validation raised an error: {exc}"]

        if not isinstance(errors, list):
            return ["Evidence validation returned an unexpected result"]

        return [f"Evidence validation: {error}" for error in errors]

    @classmethod
    def _check_verification(
        cls, results: Iterable[Any]
    ) -> list[str]:
        issues: list[str] = []

        for index, result in enumerate(results):
            status = cls._field(result, "status")
            check_id = cls._field(result, "check_id", f"check-{index + 1}")

            if status == "failed":
                issues.append(f"Verification failed: {check_id}")
            elif status == "review_required":
                issues.append(f"Verification requires review: {check_id}")
            elif status != "passed":
                issues.append(
                    f"Verification has an unknown or missing status: {check_id}"
                )

        return issues

    @classmethod
    def _check_recovery(
        cls, history: Iterable[Any]
    ) -> list[str]:
        issues: list[str] = []

        for index, decision in enumerate(history):
            action = cls._field(decision, "action")
            requires_review = cls._field(decision, "requires_review", False)
            operation_id = cls._field(
                decision, "operation_id", f"operation-{index + 1}"
            )

            if requires_review or action == "escalate":
                issues.append(
                    f"Recovery requires review: {operation_id}"
                )

        return issues

    def assess(
        self,
        *,
        ledger: Any | None = None,
        verification_results: Iterable[Any] = (),
        recovery_history: Iterable[Any] = (),
    ) -> CompletionReport:
        """Assess task completeness without blocking the agent's final response."""

        checked, deliverable_issues = self._check_deliverables()
        evidence_issues = self._check_evidence(ledger)
        verification_issues = self._check_verification(verification_results)
        recovery_issues = self._check_recovery(recovery_history)

        issues = (
            deliverable_issues
            + evidence_issues
            + verification_issues
            + recovery_issues
        )

        if deliverable_issues:
            status = "incomplete"
        elif issues:
            status = "review_required"
        else:
            status = "complete"

        return CompletionReport(
            status=status,
            complete=(status == "complete"),
            checked_deliverables=tuple(checked),
            issues=tuple(issues),
        )
