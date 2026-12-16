"""Tests for STRUCTURA AI failure recovery."""

import unittest

# Bootstrap the project's src directory for standalone test execution.
from harness import EvidenceLedger

from structura.recovery import (
    FailureCategory,
    RecoveryAction,
    RecoveryController,
)


class RecoveryControllerTests(unittest.TestCase):

    def test_classifies_timeout(self):
        self.assertEqual(
            RecoveryController.classify("Operation timed out"),
            FailureCategory.TIMEOUT,
        )

    def test_classifies_rate_limit(self):
        self.assertEqual(
            RecoveryController.classify("HTTP 429 rate limit exceeded"),
            FailureCategory.RATE_LIMIT,
        )

    def test_classifies_transient_failure(self):
        self.assertEqual(
            RecoveryController.classify("Connection reset by peer"),
            FailureCategory.TRANSIENT,
        )

    def test_classifies_validation_failure(self):
        self.assertEqual(
            RecoveryController.classify("Invalid input schema"),
            FailureCategory.VALIDATION,
        )

    def test_classifies_permission_failure(self):
        self.assertEqual(
            RecoveryController.classify("Permission denied"),
            FailureCategory.PERMISSION,
        )

    def test_classifies_missing_resource(self):
        self.assertEqual(
            RecoveryController.classify("File not found"),
            FailureCategory.RESOURCE_NOT_FOUND,
        )

    def test_unknown_failure_requires_review(self):
        controller = RecoveryController()
        decision = controller.decide("op-1", "Unexpected failure")

        self.assertEqual(decision.category, "unknown")
        self.assertEqual(decision.action, RecoveryAction.ESCALATE.value)
        self.assertTrue(decision.requires_review)

    def test_timeout_allows_retry(self):
        controller = RecoveryController()
        decision = controller.decide("op-1", TimeoutError("timed out"))

        self.assertEqual(decision.action, RecoveryAction.RETRY.value)
        self.assertTrue(decision.recoverable)
        self.assertFalse(decision.requires_review)

    def test_retry_attempts_are_bounded(self):
        controller = RecoveryController(max_attempts=2)

        first = controller.decide("op-1", "connection reset")
        second = controller.decide("op-1", "connection reset")
        third = controller.decide("op-1", "connection reset")

        self.assertTrue(first.recoverable)
        self.assertTrue(second.recoverable)
        self.assertFalse(third.recoverable)
        self.assertEqual(third.action, RecoveryAction.ESCALATE.value)

    def test_retry_counter_is_per_operation(self):
        controller = RecoveryController(max_attempts=1)

        first = controller.decide("op-1", "connection reset")
        second = controller.decide("op-2", "connection reset")

        self.assertEqual(first.attempt, 1)
        self.assertEqual(second.attempt, 1)

    def test_rate_limit_uses_wait_and_retry(self):
        controller = RecoveryController(base_delay=2, max_delay=10)
        decision = controller.decide("op-1", "429 rate limit")

        self.assertEqual(
            decision.action, RecoveryAction.WAIT_AND_RETRY.value
        )
        self.assertEqual(decision.delay_seconds, 2)

    def test_backoff_increases_and_is_capped(self):
        controller = RecoveryController(
            max_attempts=5, base_delay=2, max_delay=5
        )

        delays = [
            controller.decide("op-1", "429 rate limit").delay_seconds
            for _ in range(5)
        ]

        self.assertEqual(delays, [2, 4, 5, 5, 5])

    def test_validation_does_not_retry(self):
        controller = RecoveryController()
        decision = controller.decide("op-1", "invalid input")

        self.assertEqual(
            decision.action, RecoveryAction.CORRECT_INPUT.value
        )
        self.assertFalse(decision.recoverable)
        self.assertTrue(decision.requires_review)

    def test_missing_resource_requests_inspection(self):
        controller = RecoveryController()
        decision = controller.decide("op-1", "file not found")

        self.assertEqual(
            decision.action, RecoveryAction.INSPECT_CONTEXT.value
        )

    def test_permission_failure_escalates(self):
        controller = RecoveryController()
        decision = controller.decide("op-1", "permission denied")

        self.assertEqual(decision.action, RecoveryAction.ESCALATE.value)

    def test_success_resets_attempt_counter(self):
        controller = RecoveryController(max_attempts=2)
        controller.decide("op-1", "connection reset")
        controller.decide("op-1", "connection reset")

        controller.record_success("op-1")

        self.assertEqual(controller.attempts_for("op-1"), 0)
        next_decision = controller.decide("op-1", "connection reset")
        self.assertEqual(next_decision.attempt, 1)

    def test_history_records_decisions(self):
        controller = RecoveryController()
        controller.decide("op-1", "timed out")
        controller.decide("op-2", "permission denied")

        self.assertEqual(len(controller.history), 2)
        self.assertEqual(len(controller.export_history()), 2)

    def test_summary_counts_actions(self):
        controller = RecoveryController()
        controller.decide("op-1", "timed out")
        controller.decide("op-2", "permission denied")
        controller.decide("op-3", "file not found")

        summary = controller.summary()
        self.assertEqual(summary["retry"], 1)
        self.assertEqual(summary["escalate"], 1)
        self.assertEqual(summary["inspect_context"], 1)

    def test_invalid_configuration_rejected(self):
        with self.assertRaises(ValueError):
            RecoveryController(max_attempts=0)

        with self.assertRaises(ValueError):
            RecoveryController(base_delay=5, max_delay=2)

    def test_invalid_operation_id_rejected(self):
        controller = RecoveryController()
        with self.assertRaises(ValueError):
            controller.decide("", "timed out")

    def test_invalid_failure_type_rejected(self):
        with self.assertRaises(TypeError):
            RecoveryController.classify(123)


    def test_non_finite_recovery_delays_rejected(self):
        invalid_values = [
            float("nan"),
            float("inf"),
            float("-inf"),
        ]

        for value in invalid_values:
            with self.subTest(parameter="base_delay", value=value):
                with self.assertRaises(ValueError):
                    RecoveryController(base_delay=value)

            with self.subTest(parameter="max_delay", value=value):
                with self.assertRaises(ValueError):
                    RecoveryController(max_delay=value)

    def test_unrepresentably_large_integer_delay_rejected(self):
        huge_integer = 10 ** 10000

        with self.assertRaises(ValueError):
            RecoveryController(base_delay=huge_integer)

        with self.assertRaises(ValueError):
            RecoveryController(max_delay=huge_integer)

    def test_boolean_recovery_delays_rejected(self):
        with self.assertRaises(TypeError):
            RecoveryController(base_delay=True)

        with self.assertRaises(TypeError):
            RecoveryController(max_delay=False)



if __name__ == "__main__":
    unittest.main()
