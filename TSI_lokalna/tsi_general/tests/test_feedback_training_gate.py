import json
import tempfile
import unittest
from pathlib import Path

from feedback_training_gate import build_verified_feedback_candidate


class FeedbackTrainingGateTests(unittest.TestCase):
    def make_inputs(self, root, count=12):
        staging = root / "staging.jsonl"
        reviews = root / "reviews.json"
        records, decisions = [], []
        for i in range(count):
            identifier = f"feedback-{i}"
            records.append({
                "schema": "tsi.feedback-example/1",
                "prompt": f"What is fact {i}?",
                "answer": f"Fact {i}.",
                "provenance": {
                    "source": "explicit_user_correction",
                    "feedback_id": identifier,
                    "authority": "user_provided_correction",
                    "verified_as_fact": False
                },
                "training_eligible": False
            })
            decisions.append({
                "feedback_id": identifier,
                "decision": "verified_for_training",
                "reviewer": "independent-review",
                "evidence_ref": f"source:{i}",
                "note": "Sprawdzone z niezależnym źródłem."
            })
        staging.write_text("".join(json.dumps(x) + "\n" for x in records), encoding="utf-8")
        reviews.write_text(json.dumps({
            "schema": "tsi.feedback-review/1",
            "reviews": decisions
        }), encoding="utf-8")
        return staging, reviews

    def test_requires_explicit_opt_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            staging, reviews = self.make_inputs(root)
            with self.assertRaises(PermissionError):
                build_verified_feedback_candidate(staging, reviews, root / "out.jsonl")

    def test_creates_grouped_train_validation_and_holdout_without_training(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            staging, reviews = self.make_inputs(root)
            result = build_verified_feedback_candidate(
                staging, reviews, root / "candidate.jsonl",
                confirm_verified_data=True
            )
            rows = [json.loads(line) for line in (root / "candidate.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(result["records"], 12)
            self.assertEqual(set(x["split"] for x in rows), {"train", "validation", "hold_out"})
            self.assertTrue(all(x["training_eligible"] for x in rows))
            self.assertFalse(result["training_started"])
            self.assertFalse(result["weights_changed"])
            self.assertFalse(result["trainer_connected"])

    def test_normalized_prompt_variants_cannot_cross_splits(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            staging, reviews = self.make_inputs(root)
            rows = [json.loads(line) for line in staging.read_text(encoding="utf-8").splitlines()]
            rows[1]["prompt"] = "  WHAT is fact 0?! "
            rows[1]["answer"] = rows[0]["answer"]
            rows[1]["provenance"]["feedback_id"] = "feedback-1"
            staging.write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
            result = build_verified_feedback_candidate(
                staging, reviews, root / "candidate.jsonl",
                confirm_verified_data=True
            )
            out = [json.loads(line) for line in (root / "candidate.jsonl").read_text(encoding="utf-8").splitlines()]
            grouped = {}
            for item in out:
                grouped.setdefault(item["prompt_group"], set()).add(item["split"])
            self.assertTrue(all(len(splits) == 1 for splits in grouped.values()))
            self.assertEqual(result["independent_prompt_groups"], 11)

    def test_rejects_missing_evidence_and_conflicting_answers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            staging, reviews = self.make_inputs(root)
            manifest = json.loads(reviews.read_text(encoding="utf-8"))
            manifest["reviews"][0]["evidence_ref"] = ""
            reviews.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaises(ValueError):
                build_verified_feedback_candidate(
                    staging, reviews, root / "bad.jsonl", confirm_verified_data=True
                )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            staging, reviews = self.make_inputs(root)
            rows = [json.loads(line) for line in staging.read_text(encoding="utf-8").splitlines()]
            rows[1]["prompt"] = rows[0]["prompt"]
            staging.write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
            with self.assertRaises(ValueError):
                build_verified_feedback_candidate(
                    staging, reviews, root / "bad.jsonl", confirm_verified_data=True
                )


if __name__ == "__main__":
    unittest.main()
