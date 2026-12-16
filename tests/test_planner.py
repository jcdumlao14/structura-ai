"""Tests for deterministic engineering task planning."""

import json
import tempfile
import unittest
from pathlib import Path

# Load the project compatibility shim before importing src/structura.
from harness import EvidenceLedger
from structura.planner import TaskPlanner



class TaskPlannerTests(unittest.TestCase):

    def make_plan(self):
        plan = TaskPlanner("PLE-001", "Structural design review")
        plan.add_step(
            "inspect",
            "Inspect supplied project files",
            required_inputs=("design.pdf",),
            expected_deliverables=("inspection.json",),
        )
        plan.add_step(
            "calculate",
            "Perform the required engineering calculations",
            required_inputs=("inspection.json",),
            expected_deliverables=("calculations.xlsx",),
            dependencies=("inspect",),
        )
        plan.add_step(
            "report",
            "Prepare the final engineering report",
            expected_deliverables=("report.pdf",),
            dependencies=("calculate",),
        )
        return plan

    def test_add_step(self):
        plan = self.make_plan()
        self.assertEqual(len(plan.steps), 3)
        self.assertEqual(plan.get_step("inspect").status, "pending")

    def test_duplicate_step_rejected(self):
        plan = TaskPlanner("T1", "Test")
        plan.add_step("A", "First step")
        with self.assertRaises(ValueError):
            plan.add_step("A", "Duplicate step")

    def test_empty_task_id_rejected(self):
        with self.assertRaises(ValueError):
            TaskPlanner("", "Test")

    def test_empty_description_rejected(self):
        plan = TaskPlanner("T1", "Test")
        with self.assertRaises(ValueError):
            plan.add_step("A", " ")

    def test_string_inputs_rejected(self):
        plan = TaskPlanner("T1", "Test")
        with self.assertRaises(TypeError):
            plan.add_step("A", "Step", required_inputs="file.pdf")

    def test_duplicate_dependencies_rejected(self):
        plan = TaskPlanner("T1", "Test")
        with self.assertRaises(ValueError):
            plan.add_step("A", "Step", dependencies=("B", "B"))

    def test_self_dependency_rejected(self):
        plan = TaskPlanner("T1", "Test")
        with self.assertRaises(ValueError):
            plan.add_step("A", "Step", dependencies=("A",))

    def test_missing_dependency_detected(self):
        plan = TaskPlanner("T1", "Test")
        plan.add_step("A", "Step", dependencies=("MISSING",))
        self.assertTrue(any("missing dependency" in e for e in plan.validate()))

    def test_circular_dependency_detected(self):
        plan = TaskPlanner("T1", "Test")
        plan.add_step("A", "Step A", dependencies=("B",))
        plan.add_step("B", "Step B", dependencies=("A",))
        self.assertTrue(any("Circular dependency" in e for e in plan.validate()))

    def test_first_step_is_ready(self):
        plan = self.make_plan()
        self.assertEqual(
            [step.step_id for step in plan.ready_steps()],
            ["inspect"],
        )

    def test_dependent_step_not_ready(self):
        plan = self.make_plan()
        self.assertNotIn(
            "calculate",
            [step.step_id for step in plan.ready_steps()],
        )

    def test_cannot_start_step_with_unfinished_dependency(self):
        plan = self.make_plan()
        with self.assertRaises(ValueError):
            plan.start_step("calculate")

    def test_start_and_complete_step(self):
        plan = self.make_plan()
        plan.start_step("inspect")
        plan.complete_step("inspect", "Input files inspected.")
        self.assertEqual(plan.get_step("inspect").status, "completed")
        self.assertEqual(
            [step.step_id for step in plan.ready_steps()],
            ["calculate"],
        )

    def test_cannot_complete_pending_step(self):
        plan = self.make_plan()
        with self.assertRaises(ValueError):
            plan.complete_step("inspect")

    def test_cannot_start_step_twice(self):
        plan = self.make_plan()
        plan.start_step("inspect")
        with self.assertRaises(ValueError):
            plan.start_step("inspect")

    def test_block_step(self):
        plan = self.make_plan()
        plan.block_step("inspect", "Required drawing is missing.")
        self.assertEqual(plan.get_step("inspect").status, "blocked")

    def test_review_required_step(self):
        plan = self.make_plan()
        plan.require_review("inspect", "Ambiguous drawing dimension.")
        self.assertEqual(
            plan.get_step("inspect").status,
            "review_required",
        )

    def test_reset_blocked_step(self):
        plan = self.make_plan()
        plan.block_step("inspect", "Missing input.")
        plan.reset_step("inspect", "Input has now been supplied.")
        self.assertEqual(plan.get_step("inspect").status, "pending")

    def test_reset_requires_reason(self):
        plan = self.make_plan()
        plan.block_step("inspect", "Missing input.")
        with self.assertRaises(ValueError):
            plan.reset_step("inspect", "")

    def test_unknown_step_rejected(self):
        plan = self.make_plan()
        with self.assertRaises(KeyError):
            plan.get_step("UNKNOWN")

    def test_summary_counts_statuses(self):
        plan = self.make_plan()
        plan.start_step("inspect")
        summary = plan.summary()
        self.assertEqual(summary["total_steps"], 3)
        self.assertEqual(summary["status_counts"]["in_progress"], 1)
        self.assertTrue(summary["valid"])

    def test_json_round_trip(self):
        plan = self.make_plan()
        plan.start_step("inspect")
        plan.complete_step("inspect", "Inspected.")
        restored = TaskPlanner.from_dict(plan.to_dict())

        self.assertEqual(restored.task_id, plan.task_id)
        self.assertEqual(restored.title, plan.title)
        self.assertEqual(
            restored.get_step("inspect").status,
            "completed",
        )
        self.assertEqual(
            restored.get_step("calculate").dependencies,
            ("inspect",),
        )

    def test_export_and_load(self):
        plan = self.make_plan()
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "nested" / "plan.json"
            plan.export(target)
            restored = TaskPlanner.load(target)
            self.assertEqual(restored.to_dict(), plan.to_dict())

    def test_invalid_plan_cannot_be_exported(self):
        plan = TaskPlanner("T1", "Test")
        plan.add_step("A", "Step", dependencies=("MISSING",))
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                plan.export(Path(directory) / "plan.json")

    def test_invalid_payload_rejected(self):
        with self.assertRaises(ValueError):
            TaskPlanner.from_dict({
                "task_id": "T1",
                "title": "Test",
                "steps": {},
                "unexpected": True,
            })

    def test_non_object_payload_rejected(self):
        with self.assertRaises(TypeError):
            TaskPlanner.from_dict([])


    def test_invalid_status_type_is_reported_without_crashing(self):
        plan = self.make_plan()
        plan.get_step("inspect").status = []

        errors = plan.validate()
        self.assertTrue(any("invalid status" in error for error in errors))

    def test_malformed_step_fields_are_reported(self):
        plan = self.make_plan()
        step = plan.get_step("inspect")
        step.description = None
        step.notes = []
        step.dependencies = ["calculate"]

        errors = plan.validate()
        self.assertTrue(any("description" in error for error in errors))
        self.assertTrue(any("notes" in error for error in errors))
        self.assertTrue(any("dependencies" in error for error in errors))

    def test_summary_handles_invalid_plan(self):
        plan = self.make_plan()
        plan.get_step("inspect").status = []

        summary = plan.summary()
        self.assertFalse(summary["valid"])
        self.assertEqual(summary["ready_step_ids"], [])
        self.assertTrue(summary["validation_errors"])

    def test_from_dict_rejects_invalid_status_types(self):
        invalid_statuses = (
            [],
            {},
            None,
            1,
        )

        for invalid_status in invalid_statuses:
            with self.subTest(status=invalid_status):
                payload = self.make_plan().to_dict()
                payload["steps"]["inspect"]["status"] = invalid_status

                with self.assertRaises(ValueError):
                    TaskPlanner.from_dict(payload)

    def test_from_dict_rejects_mismatched_step_id(self):
        payload = self.make_plan().to_dict()
        payload["steps"]["inspect"]["step_id"] = "different"

        with self.assertRaises(ValueError):
            TaskPlanner.from_dict(payload)

    def test_duplicate_inputs_after_whitespace_normalization_rejected(self):
        plan = TaskPlanner("T1", "Test")

        with self.assertRaises(ValueError):
            plan.add_step(
                "A",
                "Inspect files",
                required_inputs=("drawing.pdf", " drawing.pdf "),
            )

    def test_complete_step_rejects_invalid_notes_without_state_change(self):
        plan = self.make_plan()
        plan.start_step("inspect")

        with self.assertRaises(TypeError):
            plan.complete_step("inspect", None)

        self.assertEqual(
            plan.get_step("inspect").status,
            "in_progress",
        )



if __name__ == "__main__":
    unittest.main(verbosity=2)
