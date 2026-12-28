import tempfile
import unittest
from pathlib import Path

from store import Store
from context_memory import memory
from answer_feedback import AnswerFeedbackMemory
from assistant import Assistant


class AnswerFeedbackTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp.name) / "memory.sqlite")
        self.session = "session-a"
        self.profile = "profile-a"
        self.registry = memory(type("App", (), {"store": self.store})(), self.session)
        self.registry.response("Kiedy urodziła się Ada Lovelace?", {"answer": "Rok 1816.", "status": "ready"})
        self.ref = self.registry.latest_response()
        self.feedback = AnswerFeedbackMemory(self.store)

    def tearDown(self):
        self.temp.cleanup()

    def test_explicit_correction_is_recalled_for_exact_question(self):
        saved = self.feedback.save(self.session, self.profile,
                                   {"id": self.ref["id"], "revision": self.ref["revision"]},
                                   "Urodziła się 10 grudnia 1815 roku.")
        self.assertEqual(saved["state"], "approved_by_user")
        result = self.feedback.lookup(self.profile, "  KIEDY urodziła się Ada Lovelace? ")
        self.assertEqual(result["answer"], "Urodziła się 10 grudnia 1815 roku.")
        self.assertFalse(result["verified_as_fact"])

    def test_correction_is_isolated_by_profile(self):
        self.feedback.save(self.session, self.profile,
                           {"id": self.ref["id"], "revision": self.ref["revision"]},
                           "Poprawiona odpowiedź.")
        self.assertIsNone(self.feedback.lookup("another-profile", "Kiedy urodziła się Ada Lovelace?"))

    def test_similar_but_not_identical_question_does_not_match(self):
        self.feedback.save(self.session, self.profile,
                           {"id": self.ref["id"], "revision": self.ref["revision"]},
                           "Poprawiona odpowiedź.")
        self.assertIsNone(self.feedback.lookup(self.profile, "Gdzie urodziła się Ada Lovelace?"))

    def test_conflicting_user_corrections_require_clarification(self):
        ref = {"id": self.ref["id"], "revision": self.ref["revision"]}
        self.feedback.save(self.session, self.profile, ref, "Wersja A.")
        self.feedback.save(self.session, self.profile, ref, "Wersja B.")
        self.assertEqual(self.feedback.lookup(self.profile, "Kiedy urodziła się Ada Lovelace?")["state"], "conflict")

    def test_cannot_attach_feedback_to_unknown_response(self):
        with self.assertRaises(ValueError):
            self.feedback.save(self.session, self.profile,
                               {"id": "response-" + "0" * 32, "revision": 1},
                               "Poprawka.")

    def test_assistant_reuses_saved_correction_before_normal_routing(self):
        self.feedback.save(self.session, self.profile,
                           {"id": self.ref["id"], "revision": self.ref["revision"]},
                           "Urodziła się 10 grudnia 1815 roku.")
        assistant = Assistant.__new__(Assistant)
        assistant.store = self.store
        result = assistant.handle(
            {"mode": "auto", "text": "Kiedy urodziła się Ada Lovelace?"},
            self.session,
            memory_profile=self.profile
        )
        self.assertEqual(result["status"], "user_corrected_answer")
        self.assertEqual(result["answer"], "Urodziła się 10 grudnia 1815 roku.")
        self.assertFalse(result["correction_memory"]["verified_as_fact"])

    def test_conflict_can_be_resolved_explicitly(self):
        ref = {"id": self.ref["id"], "revision": self.ref["revision"]}
        first = self.feedback.save(self.session, self.profile, ref, "Wersja A.")
        self.feedback.save(self.session, self.profile, ref, "Wersja B.")
        self.assertEqual(self.feedback.lookup(self.profile, "Kiedy urodziła się Ada Lovelace?")["state"], "conflict")
        self.feedback.resolve(self.profile, first["id"])
        result = self.feedback.lookup(self.profile, "Kiedy urodziła się Ada Lovace?")
        self.assertEqual(result["answer"], "Wersja A.")


if __name__ == "__main__":
    unittest.main()
