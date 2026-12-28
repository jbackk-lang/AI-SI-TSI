"""Manual evidence gate for turning feedback into an isolated training candidate.

This module does not train a model and is not imported by the rehearsal trainer.
Every included correction must have a separate review decision and evidence reference.
"""
import hashlib
import json
import os
import re
import unicodedata
from pathlib import Path


STAGING_SCHEMA = "tsi.feedback-example/1"
REVIEW_SCHEMA = "tsi.feedback-review/1"
OUTPUT_SCHEMA = "tsi.verified-feedback-example/1"


def normalize_prompt(value):
    value = unicodedata.normalize("NFKC", value).casefold()
    value = re.sub(r"[^\\w]+", " ", value, flags=re.UNICODE)
    return " ".join(value.split())


def _read_jsonl(path):
    records = []
    with Path(path).open("r", encoding="utf-8") as stream:
        for line_number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Niepoprawny JSONL w wierszu {line_number}") from exc
    return records


def _assign_splits(keys, seed, train_fraction, validation_fraction):
    ordered = sorted(
        keys,
        key=lambda key: hashlib.sha256(f"{seed}\\0{key}".encode("utf-8")).hexdigest()
    )
    count = len(ordered)
    train_count = max(1, int(count * train_fraction))
    validation_count = max(1, int(count * validation_fraction))
    if train_count + validation_count >= count:
        raise ValueError("Za mało niezależnych pytań na train/validation/hold-out.")
    assignments = {}
    for index, key in enumerate(ordered):
        if index < train_count:
            split = "train"
        elif index < train_count + validation_count:
            split = "validation"
        else:
            split = "hold_out"
        assignments[key] = split
    return assignments


def build_verified_feedback_candidate(
    staging_path,
    review_path,
    output_path,
    *,
    confirm_verified_data=False,
    seed="tsi-feedback-v1",
    train_fraction=0.70,
    validation_fraction=0.15,
):
    """Build a review-approved JSONL candidate; never modifies weights or trainer state.

    Review manifest:
      {"schema":"tsi.feedback-review/1","reviews":[
        {"feedback_id":"...", "decision":"verified_for_training",
         "reviewer":"human", "evidence_ref":"source-id-or-url", "note":"..."},
        {"feedback_id":"...", "decision":"rejected", "note":"..."}
      ]}
    """
    if confirm_verified_data is not True:
        raise PermissionError("Wymagane jawne potwierdzenie utworzenia zbioru kandydackiego.")
    if not isinstance(seed, str) or not seed.strip():
        raise ValueError("Seed musi być niepustym tekstem.")
    if not (0 < train_fraction < 1 and 0 < validation_fraction < 1):
        raise ValueError("Udziały train i validation muszą być z przedziału (0, 1).")
    if train_fraction + validation_fraction >= 1:
        raise ValueError("Musi pozostać niezerowy udział hold-out.")

    staging = Path(staging_path)
    review_file = Path(review_path)
    destination = Path(output_path)
    if destination.exists():
        raise FileExistsError(f"Plik docelowy już istnieje: {destination}")
    if destination.resolve() in {staging.resolve(), review_file.resolve()}:
        raise ValueError("Plik wynikowy nie może nadpisywać wejścia.")
    if not staging.is_file() or not review_file.is_file():
        raise FileNotFoundError("Brakuje pliku staging lub manifestu recenzji.")

    staged = _read_jsonl(staging)
    manifest = json.loads(review_file.read_text(encoding="utf-8"))
    if manifest.get("schema") != REVIEW_SCHEMA or not isinstance(manifest.get("reviews"), list):
        raise ValueError("Nieprawidłowy schemat manifestu recenzji.")

    by_id = {}
    for review in manifest["reviews"]:
        if not isinstance(review, dict):
            raise ValueError("Każda recenzja musi być obiektem.")
        identifier = review.get("feedback_id")
        if not isinstance(identifier, str) or not identifier:
            raise ValueError("Recenzja nie ma feedback_id.")
        if identifier in by_id:
            raise ValueError(f"Powielona recenzja: {identifier}")
        if review.get("decision") not in {"verified_for_training", "rejected"}:
            raise ValueError(f"Nieznana decyzja recenzji: {identifier}")
        by_id[identifier] = review

    seen_ids = set()
    accepted = []
    for item in staged:
        if item.get("schema") != STAGING_SCHEMA or item.get("training_eligible") is not False:
            raise ValueError("Wejście nie jest bezpiecznym zbiorem staging.")
        provenance = item.get("provenance")
        if not isinstance(provenance, dict) or provenance.get("verified_as_fact") is not False:
            raise ValueError("Staging musi jawnie oznaczać poprawki jako niezweryfikowane.")
        identifier = provenance.get("feedback_id")
        if not isinstance(identifier, str) or identifier in seen_ids:
            raise ValueError("Brak lub duplikat feedback_id w staging.")
        seen_ids.add(identifier)
        if identifier not in by_id:
            raise ValueError(f"Brak jawnej decyzji recenzji dla {identifier}.")
        review = by_id[identifier]
        if review["decision"] == "rejected":
            continue
        for field in ("reviewer", "evidence_ref", "note"):
            if not isinstance(review.get(field), str) or not review[field].strip():
                raise ValueError(f"Brak pola {field} dla zweryfikowanej poprawki {identifier}.")
        prompt, answer = item.get("prompt"), item.get("answer")
        if not isinstance(prompt, str) or not prompt.strip() or not isinstance(answer, str) or not answer.strip():
            raise ValueError(f"Niepełna para prompt/answer: {identifier}.")
        key = normalize_prompt(prompt)
        if not key:
            raise ValueError(f"Puste pytanie po normalizacji: {identifier}.")
        accepted.append({
            "schema": OUTPUT_SCHEMA,
            "feedback_id": identifier,
            "prompt": prompt,
            "answer": answer,
            "prompt_group": hashlib.sha256(key.encode("utf-8")).hexdigest(),
            "review": {
                "decision": "verified_for_training",
                "reviewer": review["reviewer"].strip(),
                "evidence_ref": review["evidence_ref"].strip(),
                "note": review["note"].strip(),
            },
            "source_provenance": provenance,
        })

    extra_reviews = set(by_id) - seen_ids
    if extra_reviews:
        raise ValueError("Manifest zawiera recenzje dla nieistniejących feedback_id.")
    if not accepted:
        raise ValueError("Brak poprawek zatwierdzonych jako verified_for_training.")

    answers_by_group = {}
    for item in accepted:
        answers_by_group.setdefault(item["prompt_group"], set()).add(item["answer"])
    conflicts = [group for group, answers in answers_by_group.items() if len(answers) > 1]
    if conflicts:
        raise ValueError("Sprzeczne odpowiedzi dla tego samego znormalizowanego pytania; wymagany przegląd.")

    if len(answers_by_group) < 10:
        raise ValueError("Wymagane jest co najmniej 10 niezależnych grup pytań dla train/validation/hold-out.")
    splits = _assign_splits(
        answers_by_group, seed, train_fraction, validation_fraction
    )
    for item in accepted:
        item["split"] = splits[item["prompt_group"]]
        item["training_eligible"] = True

    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".tmp")
    try:
        with temporary.open("x", encoding="utf-8", newline="\\n") as stream:
            for item in accepted:
                stream.write(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, destination)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass

    counts = {name: sum(item["split"] == name for item in accepted)
              for name in ("train", "validation", "hold_out")}
    return {
        "path": str(destination),
        "records": len(accepted),
        "independent_prompt_groups": len(answers_by_group),
        "split_counts": counts,
        "training_started": False,
        "weights_changed": False,
        "trainer_connected": False,
    }
