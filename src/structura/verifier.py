"""Independent deterministic verification of engineering results."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math
from numbers import Real
from typing import Any

from structura.evidence import EvidenceLedger
from structura.unit_guard import UnitGuard


@dataclass(frozen=True)
class VerificationResult:
    """Outcome of one deterministic verification check."""

    check_id: str
    status: str
    message: str
    expected: float | None = None
    actual: float | None = None
    unit: str | None = None
    absolute_error: float | None = None
    allowed_error: float | None = None
    evidence_id: str | None = None

    @property
    def passed(self) -> bool:
        return self.status == "passed"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class EngineeringVerifier:
    """Checks numerical results and updates traceable evidence records."""

    VALID_STATUSES = {"passed", "failed", "review_required"}

    def __init__(self, ledger: EvidenceLedger | None = None) -> None:
        self.ledger = ledger
        self.results: list[VerificationResult] = []

    @staticmethod
    def _finite_number(value: Real, name: str) -> float:
        if isinstance(value, bool) or not isinstance(value, Real):
            raise TypeError(f"{name} must be a real number.")

        result = float(value)
        if not math.isfinite(result):
            raise ValueError(f"{name} must be finite.")

        return result

    def check_numeric(
        self,
        expected: Real,
        actual: Real,
        unit: str,
        *,
        actual_unit: str | None = None,
        absolute_tolerance: float = 1e-9,
        relative_tolerance: float = 1e-6,
        check_id: str = "numeric-check",
        evidence_id: str | None = None,
    ) -> VerificationResult:
        """Compare two values after converting them to the same unit.

        The allowed error is:
            absolute_tolerance + relative_tolerance * abs(expected)

        Invalid inputs or incompatible units require review rather than
        being silently treated as a successful check.
        """
        try:
            expected_value = self._finite_number(expected, "Expected value")
            actual_value = self._finite_number(actual, "Actual value")
            abs_tol = self._finite_number(
                absolute_tolerance, "Absolute tolerance"
            )
            rel_tol = self._finite_number(
                relative_tolerance, "Relative tolerance"
            )

            if abs_tol < 0 or rel_tol < 0:
                raise ValueError("Tolerances cannot be negative.")

            expected_unit = UnitGuard.normalize_unit(unit)
            supplied_actual_unit = actual_unit or unit
            converted_actual = UnitGuard.convert(
                actual_value, supplied_actual_unit, expected_unit
            )

            error = abs(expected_value - converted_actual)
            allowed_error = abs_tol + rel_tol * abs(expected_value)
            passed = error <= allowed_error

            result = VerificationResult(
                check_id=check_id,
                status="passed" if passed else "failed",
                message=(
                    "Values agree within the configured tolerance."
                    if passed
                    else "Values differ beyond the configured tolerance."
                ),
                expected=expected_value,
                actual=converted_actual,
                unit=expected_unit,
                absolute_error=error,
                allowed_error=allowed_error,
                evidence_id=evidence_id,
            )

        except (TypeError, ValueError, OverflowError) as exc:
            result = VerificationResult(
                check_id=check_id,
                status="review_required",
                message=f"Verification could not be completed: {exc}",
                evidence_id=evidence_id,
            )

        self.results.append(result)
        self._update_evidence(result)
        return result

    def check_range(
        self,
        value: Real,
        minimum: Real,
        maximum: Real,
        unit: str,
        *,
        value_unit: str | None = None,
        check_id: str = "range-check",
        evidence_id: str | None = None,
    ) -> VerificationResult:
        """Check whether a quantity lies within an inclusive range."""
        try:
            numeric_value = self._finite_number(value, "Value")
            lower = self._finite_number(minimum, "Minimum")
            upper = self._finite_number(maximum, "Maximum")

            if lower > upper:
                raise ValueError("Minimum cannot exceed maximum.")

            target_unit = UnitGuard.normalize_unit(unit)
            source_unit = value_unit or unit
            converted_value = UnitGuard.convert(
                numeric_value, source_unit, target_unit
            )

            passed = lower <= converted_value <= upper

            result = VerificationResult(
                check_id=check_id,
                status="passed" if passed else "failed",
                message=(
                    "Value is within the permitted range."
                    if passed
                    else "Value is outside the permitted range."
                ),
                expected=lower,
                actual=converted_value,
                unit=target_unit,
                absolute_error=(
                    0.0 if passed else min(
                        abs(converted_value - lower),
                        abs(converted_value - upper),
                    )
                ),
                allowed_error=None,
                evidence_id=evidence_id,
            )

        except (TypeError, ValueError, OverflowError) as exc:
            result = VerificationResult(
                check_id=check_id,
                status="review_required",
                message=f"Range check could not be completed: {exc}",
                evidence_id=evidence_id,
            )

        self.results.append(result)
        self._update_evidence(result)
        return result

    def _update_evidence(self, result: VerificationResult) -> None:
        """Update an associated evidence record when a ledger is available."""
        if self.ledger is None or result.evidence_id is None:
            return

        try:
            record = self.ledger.get(result.evidence_id)
        except KeyError:
            return

        record.verification_status = result.status

    def summary(self) -> dict[str, int]:
        """Return counts of verification outcomes."""
        return {
            status: sum(
                result.status == status for result in self.results
            )
            for status in ("passed", "failed", "review_required")
        }

    def export_results(self) -> list[dict[str, Any]]:
        """Return verification results as JSON-compatible dictionaries."""
        return [result.to_dict() for result in self.results]
