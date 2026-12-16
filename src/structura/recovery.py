"""Deadline-aware, bounded failure recovery for STRUCTURA AI."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
import math
from typing import Any


class FailureCategory(str, Enum):
    TRANSIENT = "transient"
    TIMEOUT = "timeout"
    RATE_LIMIT = "rate_limit"
    VALIDATION = "validation"
    PERMISSION = "permission"
    RESOURCE_NOT_FOUND = "resource_not_found"
    UNKNOWN = "unknown"


class RecoveryAction(str, Enum):
    RETRY = "retry"
    WAIT_AND_RETRY = "wait_and_retry"
    CORRECT_INPUT = "correct_input"
    INSPECT_CONTEXT = "inspect_context"
    ESCALATE = "escalate"


@dataclass(frozen=True)
class RecoveryDecision:
    operation_id: str
    category: str
    action: str
    recoverable: bool
    attempt: int
    max_attempts: int
    requires_review: bool
    reason: str
    delay_seconds: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class RecoveryController:
    """Classifies failures and recommends bounded recovery actions.

    This class never executes commands, sleeps, or retries operations.
    The calling agent is responsible for carrying out a decision.
    """

    DEFAULT_MAX_ATTEMPTS = 3
    DEFAULT_BASE_DELAY = 1.0
    DEFAULT_MAX_DELAY = 30.0

    _KEYWORDS = {
        FailureCategory.TIMEOUT: (
            "timeout", "timed out", "deadline exceeded",
        ),
        FailureCategory.RATE_LIMIT: (
            "rate limit", "too many requests", "429",
            "resource exhausted",
        ),
        FailureCategory.PERMISSION: (
            "permission denied", "unauthorized", "forbidden",
            "access denied", "401", "403",
        ),
        FailureCategory.RESOURCE_NOT_FOUND: (
            "file not found", "no such file", "not found",
            "does not exist", "404",
        ),
        FailureCategory.VALIDATION: (
            "validation", "invalid input", "invalid argument",
            "malformed", "schema error", "type error",
        ),
        FailureCategory.TRANSIENT: (
            "connection reset", "connection refused",
            "temporary failure", "temporarily unavailable",
            "network error", "service unavailable",
            "broken pipe",
        ),
    }

    def __init__(
        self,
        max_attempts: int = DEFAULT_MAX_ATTEMPTS,
        base_delay: float = DEFAULT_BASE_DELAY,
        max_delay: float = DEFAULT_MAX_DELAY,
    ) -> None:
        if isinstance(max_attempts, bool) or not isinstance(max_attempts, int):
            raise TypeError("max_attempts must be an integer.")
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1.")

        if isinstance(base_delay, bool) or not isinstance(base_delay, (int, float)):
            raise TypeError("base_delay must be numeric.")
        if isinstance(max_delay, bool) or not isinstance(max_delay, (int, float)):
            raise TypeError("max_delay must be numeric.")

        try:
            base_delay_value = float(base_delay)
            max_delay_value = float(max_delay)
        except OverflowError as exc:
            raise ValueError(
                "Recovery delays must be finite, representable numbers."
            ) from exc

        if not math.isfinite(base_delay_value) or not math.isfinite(max_delay_value):
            raise ValueError("Recovery delays must be finite numbers.")

        if base_delay_value < 0 or max_delay_value < 0:
            raise ValueError("Recovery delays cannot be negative.")

        if base_delay_value > max_delay_value:
            raise ValueError("base_delay cannot exceed max_delay.")

        self.max_attempts = max_attempts
        self.base_delay = base_delay_value
        self.max_delay = max_delay_value
        self._attempts: dict[str, int] = {}
        self._history: list[RecoveryDecision] = []

    @classmethod
    def classify(cls, failure: BaseException | str) -> FailureCategory:
        """Classify an exception or failure description."""
        if isinstance(failure, BaseException):
            message = f"{type(failure).__name__}: {failure}".lower()
        elif isinstance(failure, str):
            message = failure.lower()
        else:
            raise TypeError("failure must be an exception or string.")

        for category, keywords in cls._KEYWORDS.items():
            if any(keyword in message for keyword in keywords):
                return category

        return FailureCategory.UNKNOWN

    def decide(
        self,
        operation_id: str,
        failure: BaseException | str,
    ) -> RecoveryDecision:
        """Record a failure and return its recommended recovery action."""
        if not isinstance(operation_id, str) or not operation_id.strip():
            raise ValueError("operation_id must be a non-empty string.")

        category = self.classify(failure)
        attempt = self._attempts.get(operation_id, 0) + 1
        self._attempts[operation_id] = attempt

        retryable = {
            FailureCategory.TRANSIENT,
            FailureCategory.TIMEOUT,
            FailureCategory.RATE_LIMIT,
        }

        if category in retryable and attempt <= self.max_attempts:
            recoverable = True
            requires_review = False

            if category == FailureCategory.RATE_LIMIT:
                action = RecoveryAction.WAIT_AND_RETRY
                reason = "Rate limit encountered; retry after a bounded delay."
            else:
                action = RecoveryAction.RETRY
                reason = "Temporary failure; a bounded retry is permitted."

            delay = min(
                self.base_delay * (2 ** (attempt - 1)),
                self.max_delay,
            )

        elif category == FailureCategory.VALIDATION:
            recoverable = False
            requires_review = True
            action = RecoveryAction.CORRECT_INPUT
            reason = "Input or schema needs correction before another attempt."
            delay = 0.0

        elif category == FailureCategory.RESOURCE_NOT_FOUND:
            recoverable = False
            requires_review = True
            action = RecoveryAction.INSPECT_CONTEXT
            reason = "Required resource was not found; inspect paths and context."
            delay = 0.0

        elif category in {FailureCategory.PERMISSION, FailureCategory.UNKNOWN}:
            recoverable = False
            requires_review = True
            action = RecoveryAction.ESCALATE
            reason = "Failure cannot be safely recovered automatically."
            delay = 0.0

        else:
            recoverable = False
            requires_review = True
            action = RecoveryAction.ESCALATE
            reason = "Retry limit reached; further automatic retries are blocked."
            delay = 0.0

        decision = RecoveryDecision(
            operation_id=operation_id,
            category=category.value,
            action=action.value,
            recoverable=recoverable,
            attempt=attempt,
            max_attempts=self.max_attempts,
            requires_review=requires_review,
            reason=reason,
            delay_seconds=delay,
        )

        self._history.append(decision)
        return decision

    def record_success(self, operation_id: str) -> None:
        """Reset the retry counter after an operation succeeds."""
        if not isinstance(operation_id, str) or not operation_id.strip():
            raise ValueError("operation_id must be a non-empty string.")
        self._attempts.pop(operation_id, None)

    def attempts_for(self, operation_id: str) -> int:
        """Return the current consecutive failure count for an operation."""
        return self._attempts.get(operation_id, 0)

    @property
    def history(self) -> tuple[RecoveryDecision, ...]:
        """Return an immutable snapshot of recorded decisions."""
        return tuple(self._history)

    def summary(self) -> dict[str, int]:
        """Summarize recorded decisions by action."""
        return {
            action.value: sum(
                decision.action == action.value
                for decision in self._history
            )
            for action in RecoveryAction
        }

    def export_history(self) -> list[dict[str, Any]]:
        """Return JSON-compatible recovery history."""
        return [decision.to_dict() for decision in self._history]
