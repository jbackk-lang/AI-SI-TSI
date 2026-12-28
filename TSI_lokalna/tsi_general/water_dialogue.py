"""Short and long conversations grounded in the local water lesson."""
import json
import re

from water_answer_model import assessment

LESSON = (
    ("Woda może występować jako ciecz, lód albo para wodna.",
     "Gdzie w domu można zobaczyć wodę w stanie stałym?",
     ("zamraż", "zamroz", "zamrażarce", "kostk", "lód", "lod"),
     "W zamrażarce woda może zamarznąć i utworzyć kostki lodu."),
    ("Woda z powierzchni jezior, rzek i mórz może trafiać do atmosfery.",
     "Jak nazywa się przejście ciekłej wody w parę na jej powierzchni?",
     ("parowa", "paruje"),
     "To parowanie."),
    ("Woda, która spada z chmur, może spłynąć do rzek.",
     "Co nazywamy dorzeczem?",
     ("spływ", "splyw", "dopływ", "doplyw"),
     "Dorzecze to obszar, z którego wody spływają do rzeki i jej dopływów."),
    ("Jeden litr wody to tysiąc mililitrów.",
     "Jak przeliczyć pół litra na mililitry?",
     ("500", "pięćset", "piecset"),
     "Pół litra to 500 mililitrów."),
    ("Rośliny pobierają wodę przez korzenie i oddają ją jako parę.",
     "Gdzie w roślinie woda najczęściej przechodzi do powietrza jako para?",
     ("liś", "liści", "list", "szpark"),
     "Dzieje się to głównie w liściach, przez aparaty szparkowe."),
)
COMMAND = re.compile(r"^(krótki|krotki|długi|dlugi) dialog o wodzie[.!?]?$", re.I)
STATE = "water_lesson_dialogue"


def reply(app, text, data, session):
    if data.get("mode", "auto") != "auto" or data.get("response_language") == "en" or data.get("use_material"):
        return None
    clean = text.strip().casefold()
    start = COMMAND.fullmatch(clean)
    if start:
        count = 1 if start[1] in ("krótki", "krotki") else len(LESSON)
        app.store.state(session, STATE, {"index": 0, "count": count})
        fact, question, _, _ = LESSON[0]
        return dict(status="water_dialogue", answer=fact, follow_up_question=question)
    state = app.store.state(session, STATE)
    if not state:
        return None
    if clean in ("zakończ dialog", "zakoncz dialog"):
        app.store.state(session, STATE, {})
        return dict(status="water_dialogue", answer="Zakończyłem rozmowę o wodzie.")
    # A new question belongs to the regular conversation.
    if not clean or clean.endswith("?") or re.match(r"^(co|jak|gdzie|kiedy|dlaczego|czym|ile|czy)\b", clean):
        app.store.state(session, STATE, {})
        return None
    i, count = state["index"], state["count"]
    _, _, _, explanation = LESSON[i]
    if not hasattr(app, "_water_answer_parameters"):
        path = app.root / "data/woda-model-odpowiedzi.json"
        app._water_answer_parameters = json.loads(path.read_text(encoding="utf-8"))
    judgement = assessment(i, text, app._water_answer_parameters)
    lead = {
        "correct": "Trafnie. ",
        "review": "Sprawdźmy. ",
        "uncertain": "Nie mam pewności, jak odczytać tę odpowiedź. ",
    }[judgement]
    feedback = lead + explanation
    if i + 1 == count:
        app.store.state(session, STATE, {})
        return dict(status="water_dialogue", answer=feedback, water_assessment=judgement)
    app.store.state(session, STATE, {"index": i + 1, "count": count})
    fact, question, _, _ = LESSON[i + 1]
    return dict(status="water_dialogue", answer=feedback + "\n\n" + fact, follow_up_question=question, water_assessment=judgement)
