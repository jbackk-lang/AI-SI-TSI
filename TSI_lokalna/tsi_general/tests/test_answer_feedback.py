import tempfile
import unittest
import json
import threading
import http.client
from pathlib import Path
from unittest.mock import patch

from store import Store
from context_memory import memory
from answer_feedback import AnswerFeedbackMemory
from assistant import Assistant
import server as tsi_server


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
            self.session + "-new-conversation",
            memory_profile=self.profile
        )
        self.assertEqual(result["status"], "user_corrected_answer")
        self.assertEqual(result["answer"], "Urodziła się 10 grudnia 1815 roku.")
        self.assertFalse(result["correction_memory"]["verified_as_fact"])

    def test_feedback_http_endpoint_saves_to_the_same_memory_profile(self):
        class FakeApp:
            RUNTIME_REVISION = "feedback-http-test"
            def __init__(self, root):
                self.store = Store(Path(root) / "runtime" / "memory.sqlite")

        with tempfile.TemporaryDirectory() as root:
            app = FakeApp(root)
            session = "s" * 43
            profile = "p" * 43
            response_ref = memory(type("App", (), {"store": app.store})(), session).response(
                "Jaki jest wynik testowego pytania?",
                {"answer": "Pierwotna odpowiedź.", "status": "ready"}
            )
            with patch.object(tsi_server, "Assistant", return_value=app):
                httpd = tsi_server.make_server(0, root=root)
            worker = threading.Thread(target=httpd.serve_forever, daemon=True)
            worker.start()
            try:
                payload = json.dumps({
                    "response_ref": response_ref,
                    "correction": "Poprawiona odpowiedź."
                })
                connection = http.client.HTTPConnection("127.0.0.1", httpd.server_port, timeout=5)
                connection.request(
                    "POST", "/api/feedback", body=payload,
                    headers={
                        "Content-Type": "application/json",
                        "Origin": f"http://127.0.0.1:{httpd.server_port}",
                        "Cookie": f"tsi_universal_session={session}; tsi_memory_profile={profile}"
                    }
                )
                response = connection.getresponse()
                result = json.loads(response.read())
                connection.close()
                self.assertEqual(response.status, 200)
                self.assertEqual(result["state"], "approved_by_user")
                recalled = AnswerFeedbackMemory(app.store).lookup(profile, "Jaki jest wynik testowego pytania?")
                self.assertEqual(recalled["answer"], "Poprawiona odpowiedź.")
            finally:
                httpd.lifecycle_finished = True
                httpd.shutdown()
                httpd.server_close()
                worker.join(timeout=5)

    def test_latest_explicit_correction_supersedes_older_one(self):
        ref = {"id": self.ref["id"], "revision": self.ref["revision"]}
        self.feedback.save(self.session, self.profile, ref, "Wersja A.")
        self.feedback.save(self.session, self.profile, ref, "Wersja B.")
        result = self.feedback.lookup(self.profile, "Kiedy urodziła się Ada Lovelace?")
        self.assertEqual(result["answer"], "Wersja B.")
        self.assertTrue(result["supersedes_previous"])


    def test_correction_survives_store_recreation_and_session_reset(self):
        database_path = Path(self.temp.name) / "persistent" / "memory.sqlite"
        first_store = Store(database_path)
        first_session = "session-before-restart"
        first_registry = memory(type("App", (), {"store": first_store})(), first_session)
        response_ref = first_registry.response(
            "Ile wynosi 6 razy 7?",
            {"answer": "41", "status": "ready"}
        )
        first_feedback = AnswerFeedbackMemory(first_store)
        first_feedback.save(first_session, self.profile, response_ref, "42")

        # Reopen the same SQLite file through a new Store, as after restart.
        restarted_store = Store(database_path)
        restarted_feedback = AnswerFeedbackMemory(restarted_store)
        recalled = restarted_feedback.lookup(self.profile, "Ile wynosi 6 razy 7?")
        self.assertIsNotNone(recalled)
        self.assertEqual(recalled["answer"], "42")
        self.assertFalse(recalled["verified_as_fact"])

        # A new conversation has no old response, but retains profile feedback.
        new_registry = memory(
            type("App", (), {"store": restarted_store})(),
            "session-after-reset"
        )
        self.assertIsNone(new_registry.latest_response())
        self.assertEqual(
            restarted_feedback.lookup(self.profile, "Ile wynosi 6 razy 7?")["answer"],
            "42"
        )
        self.assertIsNone(
            restarted_feedback.lookup("different-profile", "Ile wynosi 6 razy 7?")
        )


if __name__ == "__main__":
    unittest.main()
