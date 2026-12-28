import re
import sqlite3

BIRTH_QUESTION = re.compile(
    r"^(?:jaka jest data urodzenia(?: tej osoby)?\s*:\s*|"
    r"kiedy urodził[ao]? się\s+|kiedy urodziła się\s+)(.+?)\s*[?.!]*$",
    re.IGNORECASE,
)


def route(root, text, data):
    if data.get("mode", "auto") != "auto" or data.get("use_material"):
        return None
    if data.get("response_language", "pl") == "en":
        return None
    match = BIRTH_QUESTION.fullmatch(text.strip())
    if not match:
        return None
    name = " ".join(match[1].strip().split())
    path = root / "runtime/imported-knowledge.sqlite"
    if not path.is_file():
        return None
    try:
        with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as db:
            rows = db.execute(
                """SELECT DISTINCT e.qid, COALESCE(NULLIF(e.pl, ''), e.en),
                          f.state, f.value, f.src
                   FROM entities e LEFT JOIN facts f
                     ON e.qid = f.qid AND f.intent = 'birth'
                   WHERE e.pl = ? COLLATE NOCASE OR e.en = ? COLLATE NOCASE""",
                (name, name),
            ).fetchall()
    except sqlite3.OperationalError:
        return None
    if not rows:
        return None
    if len(rows) > 1:
        return dict(status="needs_clarification", answer_language="pl",
                    answer="W lokalnej bazie jest więcej niż jedna osoba o tej nazwie. Doprecyzuj, o kogo chodzi.")
    qid, label, state, value, provenance = rows[0]
    if state == "confirmed" and value and provenance:
        return dict(
            status="local_knowledge", answer_language="pl",
            answer=f"Data urodzenia osoby „{label}” to {value}.",
            sources=[dict(title=f"Wikidata · {label}", url=f"https://www.wikidata.org/wiki/{qid}", offline=True)],
            evidence=[dict(entity=qid, field="birth", value=value, provenance=provenance)],
        )
    message = (f"Lokalna baza zawiera niepewną datę urodzenia osoby „{label}”."
               if state == "uncertain"
               else f"W lokalnej bazie brakuje potwierdzonej daty urodzenia osoby „{label}”.")
    return dict(status="local_knowledge_uncertain", answer_language="pl", answer=message)
