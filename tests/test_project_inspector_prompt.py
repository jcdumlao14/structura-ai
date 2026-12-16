import ast
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SERVE = ROOT / "serve.py"


def load_system_prompt():
    tree = ast.parse(SERVE.read_text(encoding="utf-8"))

    for node in tree.body:
        if isinstance(node, ast.Assign):
            if any(
                isinstance(target, ast.Name) and target.id == "SYSTEM"
                for target in node.targets
            ):
                return ast.literal_eval(node.value)

    raise AssertionError("SYSTEM prompt assignment was not found")


class ProjectInspectorPromptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prompt = load_system_prompt()

    def test_prompt_instructs_early_project_inspection(self):
        self.assertIn("call inspect_project early", self.prompt)

    def test_prompt_requires_inventory_review(self):
        self.assertIn("Review the inventory before choosing files", self.prompt)

    def test_prompt_mentions_engineering_file_categories(self):
        for category in ("PDFs", "spreadsheets", "CAD/BIM", "engineering data"):
            with self.subTest(category=category):
                self.assertIn(category, self.prompt)

    def test_prompt_distinguishes_inventory_from_content_analysis(self):
        self.assertIn(
            "an inventory alone does not establish what a file contains",
            self.prompt,
        )

    def test_existing_structura_workflow_is_preserved(self):
        for instruction in (
            "initialize a STRUCTURA task plan",
            "record_evidence",
            "convert_units",
            "verify_numeric",
            "structura_status",
        ):
            with self.subTest(instruction=instruction):
                self.assertIn(instruction, self.prompt)


if __name__ == "__main__":
    unittest.main()
