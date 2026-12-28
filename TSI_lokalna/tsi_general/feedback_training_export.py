"""Explicit, non-training export of user-approved answer corrections.

Exporting is opt-in. The output is a reviewable staging dataset, not a trainer
input and not a claim that the corrections are verified facts.
"""
import json
import os
from pathlib import Path
from contextlib import closing


def export_feedback_dataset(store, output_path, *, confirm_user_approved_data=False):
    if confirm_user_approved_data is not True:
        raise PermissionError(
            "Eksport wymaga jawnego potwierdzenia użycia poprawek zatwierdzonych przez użytkownika."
        )

    destination = Path(output_path)
    if destination.exists():
        raise FileExistsError(f"Plik już istnieje; eksport nie nadpisuje danych: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)

    with closing(store.connect()) as db:
        rows = db.execute(
            "SELECT id, question, corrected_answer, created "
            "FROM answer_feedback WHERE state='approved_by_user' "
            "ORDER BY created, rowid"
        ).fetchall()

    temporary = destination.with_name(destination.name + ".tmp")
    try:
        with temporary.open("x", encoding="utf-8", newline="\\n") as stream:
            for feedback_id, question, answer, created in rows:
                record = {
                    "schema": "tsi.feedback-example/1",
                    "prompt": question,
                    "answer": answer,
                    "provenance": {
                        "source": "explicit_user_correction",
                        "feedback_id": feedback_id,
                        "created": created,
                        "authority": "user_provided_correction",
                        "verified_as_fact": False
                    },
                    "training_eligible": False
                }
                stream.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\\n")
            stream.flush()
            os.fsync(stream.fileno())
        # Atomic creation; never replace an existing dataset.
        os.link(temporary, destination)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass

    return {"path": str(destination), "records": len(rows), "training_started": False}
