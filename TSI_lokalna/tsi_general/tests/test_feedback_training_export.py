import json
import tempfile
import unittest
from pathlib import Path

from store import Store
from context_memory import memory
from answer_feedback import AnswerFeedbackMemory
from feedback_training_export import export_feedback_dataset


class FeedbackTrainingExportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = Store(self.root / "memory.sqlite")
        registry = memory(type("App", (), {"store": self.store})(), "session-a")
        ref = registry.response("Pytanie testowe?", {"answer": "Błędna.", "status": "ready"})
        self.feedback = AnswerFeedbackMemory(self.store)
        self.feedback.save("session-a", "private-profile-id", ref, "Poprawna odpowiedź.")

    def tearDown(self):
        self.temp.cleanup()

    def test_export_requires_explicit_opt_in(self):
        with self.assertRaises(PermissionError):
            export_feedback_dataset(self.store, self.root / "dataset.jsonl")
        self.assertFalse((self.root / "dataset.jsonl").exists())

    def test_export_contains_provenance_but_not_profile_or_fact_claim(self):
        target = self.root / "dataset.jsonl"
        result = export_feedback_dataset(
            self.store, target, confirm_user_approved_data=True
        )
        self.assertEqual(result["records"], 1)
        self.assertFalse(result["training_started"])
        row = json.loads(target.read_text(encoding="utf-8").strip())
        self.assertEqual(row["schema"], "tsi.feedback-example/1")
        self.assertEqual(row["prompt"], "Pytanie testowe?")
        self.assertEqual(row["answer"], "Poprawna odpowiedź.")
        self.assertFalse(row["provenance"]["verified_as_fact"])
        self.assertFalse(row["training_eligible"])
        self.assertNotIn("private-profile-id", target.read_text(encoding="utf-8"))

    def test_export_never_overwrites_existing_file(self):
        target = self.root / "dataset.jsonl"
        target.write_text("keep-me", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            export_feedback_dataset(
                self.store, target, confirm_user_approved_data=True
            )
        self.assertEqual(target.read_text(encoding="utf-8"), "keep-me")


if __name__ == "__main__":
    unittest.main()

# Regression coverage for explicit opt-in, provenance, and non-overwrite guarantees.
