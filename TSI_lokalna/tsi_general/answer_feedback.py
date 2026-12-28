"""User-approved, exact-question answer corrections.

These records are personal feedback, not verified facts and never change model weights.
"""
import json
import re
import unicodedata
import uuid
from contextlib import closing
from datetime import datetime, timezone


def now():
    return datetime.now(timezone.utc).isoformat()


def normalize_question(value):
    value = unicodedata.normalize("NFKC", value).casefold()
    value = re.sub(r"\s+", " ", value).strip()
    value = re.sub(r"[\s\.,;:!?]+$", "", value)
    return value


class AnswerFeedbackMemory:
    def __init__(self, store):
        self.store = store
        with closing(store.connect()) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS answer_feedback(
                    id TEXT PRIMARY KEY,
                    profile TEXT NOT NULL,
                    question_key TEXT NOT NULL,
                    question TEXT NOT NULL,
                    original_answer TEXT NOT NULL,
                    corrected_answer TEXT NOT NULL,
                    response_id TEXT NOT NULL,
                    response_revision INTEGER NOT NULL,
                    note TEXT NOT NULL,
                    state TEXT NOT NULL,
                    created TEXT NOT NULL
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS answer_feedback_lookup ON answer_feedback(profile,question_key,state)")

    def save(self, session, profile, response_ref, correction, note=""):
        if not isinstance(response_ref, dict):
            raise ValueError("Brak odnośnika do odpowiedzi.")
        identifier = response_ref.get("id")
        revision = response_ref.get("revision")
        if not isinstance(identifier, str) or not re.fullmatch(r"response-[a-f0-9]{32}", identifier):
            raise ValueError("Nieprawidłowy odnośnik do odpowiedzi.")
        if type(revision) is not int or revision < 1:
            raise ValueError("Nieprawidłowa wersja odpowiedzi.")
        if not isinstance(correction, str) or not 1 <= len(correction.strip()) <= 12000:
            raise ValueError("Poprawiona odpowiedź musi mieć od 1 do 12 000 znaków.")
        if not isinstance(note, str) or len(note) > 2000:
            raise ValueError("Uzasadnienie może mieć do 2 000 znaków.")
        with closing(self.store.connect()) as db, db:
            row = db.execute(
                "SELECT payload FROM context_evidence WHERE session=? AND id=? AND revision=? AND kind='tool_result' AND active=1",
                (session, identifier, revision)
            ).fetchone()
            if not row:
                raise ValueError("Ta odpowiedź nie jest już dostępna w bieżącej rozmowie.")
            payload = json.loads(row[0])
            question = payload.get("request", "")
            response = payload.get("response", {})
            original = response.get("answer", "")
            if not isinstance(question, str) or not question.strip() or not isinstance(original, str) or not original.strip():
                raise ValueError("Nie można powiązać poprawki z pełnym pytaniem i odpowiedzią.")
            key = normalize_question(question)
            if not key:
                raise ValueError("Pytanie nie może być puste.")
            feedback_id = uuid.uuid4().hex
            db.execute(
                "INSERT INTO answer_feedback VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                (feedback_id, profile, key, question, original, correction.strip(),
                 identifier, revision, note.strip(), "approved_by_user", now())
            )
        return {
            "id": feedback_id,
            "state": "approved_by_user",
            "question": question,
            "original_answer": original,
            "corrected_answer": correction.strip(),
            "authority": "user_provided_correction",
            "weights_changed": False
        }

    def resolve(self, profile, feedback_id):
        if not isinstance(feedback_id, str) or not re.fullmatch(r"[a-f0-9]{32}", feedback_id):
            raise ValueError("Nieprawidłowy identyfikator poprawki.")
        with closing(self.store.connect()) as db, db:
            row = db.execute(
                "SELECT question_key FROM answer_feedback WHERE id=? AND profile=? AND state='approved_by_user'",
                (feedback_id, profile)
            ).fetchone()
            if not row:
                raise ValueError("Nie znaleziono zatwierdzonej poprawki dla tego profilu.")
            db.execute(
                "UPDATE answer_feedback SET state='superseded' WHERE profile=? AND question_key=? AND state='approved_by_user'",
                (profile, row[0])
            )
            db.execute(
                "UPDATE answer_feedback SET state='approved_by_user' WHERE id=? AND profile=?",
                (feedback_id, profile)
            )
        return {"status": "resolved", "selected_id": feedback_id, "weights_changed": False}

    def lookup(self, profile, question):
        key = normalize_question(question)
        if not key:
            return None
        with closing(self.store.connect()) as db:
            candidates = db.execute(
                "SELECT id,question,corrected_answer,created,note,state,question_key FROM answer_feedback "
                "WHERE profile=? ORDER BY created",
                (profile,)
            ).fetchall()
        print("DEBUG CANDIDATES", repr(profile), repr(key), candidates)
        rows = [row[:5] for row in candidates if row[5] == "approved_by_user" and row[6] == key]
        print("DEBUG FILTERED", rows)
        if not rows:
            return None
        answers = {row[2] for row in rows}
        if len(answers) != 1:
            return {
                "state": "conflict",
                "count": len(rows),
                "corrections": [{"id": row[0], "answer": row[2], "created": row[3]} for row in rows]
            }
        row = rows[-1]
        return {
            "state": "approved_by_user",
            "id": row[0],
            "question": row[1],
            "answer": row[2],
            "note": row[4],
            "match": "exact_normalized_question",
            "authority": "user_provided_correction",
            "verified_as_fact": False
        }
