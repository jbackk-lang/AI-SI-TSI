"""Ground answers about TSI in the installed application's capabilities."""
import re
import unicodedata

STATE = "tsi_capability_topic_v1"

ANSWERS = {
    "conversation": "Prowadzę rozmowę po polsku i angielsku w zakresie funkcji panelu. Najlepiej radzę sobie z przygotowanymi lekcjami, lokalnymi definicjami i pytaniami do podanego materiału. Moja swobodna rozmowa ma ograniczony zakres.",
    "identity": "Jestem TSI, lokalnym asystentem uruchomionym na tym komputerze.",
    "origin": "Jestem TSI. Pochodzenie ewentualnego modelu zewnętrznego zależy od dostawcy wybranego w ustawieniach.",
    "languages": "Panel TSI obsługuje dwa języki: polski i angielski. Nie mam zweryfikowanej liczby języków, w których potrafię prowadzić swobodną rozmowę.",
    "language_number": "Dwa języki w panelu: polski i angielski. Liczby języków swobodnej rozmowy nie zmierzono.",
    "language_limit": "Tak. Brakuje sprawdzianu, który ustaliłby, w ilu językach potrafię swobodnie rozmawiać. Mogę potwierdzić dwie opcje języka panelu.",
    "specializations": "Nie mam ustalonej liczby specjalizacji. W panelu są działy, takie jak rozmowa, dokumenty, matematyka i analiza sygnałów. Liczba działów nie mierzy kompetencji.",
    "repetition": "Jeśli wracam do tej samej odpowiedzi, warto wskazać, czego w niej brakuje. W tym przypadku mogę podać liczbę opcji panelu: 2. Dla swobodnej rozmowy brakuje pomiaru.",
    "repetition_feedback": "Masz rację, samo powtórzenie nie wnosi niczego. Konkretny wynik to 2 języki panelu. Liczba języków swobodnej rozmowy pozostaje nieustalona.",
}

RULES = (
    ("conversation", r"(?:na ile|jak).*(?:swobodn\w+ rozmow|rozwinięt\w+ rozmow)"),
    ("origin", r"(?:jesteś|jestś|czy jesteś).*(?:chińsk\w+ model|modelem qwen)|czy jesteś qwenem"),
    ("languages", r"w ilu j[ęe]zykach|ile j[ęe]zyk[óo]w|liczb\w* (?:znanych|obsługiwanych).*j[ęe]zyk[óo]w|liczb\w* j[ęe]zyk[óo]w"),
    ("specializations", r"(?:ile|liczb\w*).*(?:masz )?specjalizacji"),
)


def normalize(text):
    return " ".join(unicodedata.normalize("NFC", text.casefold()).strip().rstrip("?!.,").split())


def reply(app, text, data, session):
    if data.get("mode", "auto") != "auto" or data.get("use_material") or data.get("response_language") == "en":
        return None
    q = normalize(text)
    topic = (app.store.state(session, STATE) or {}).get("topic")
    selected = next((key for key, pattern in RULES if re.search(pattern, q)), None)
    if topic and re.fullmatch(r"(?:to było pytanie o ciebie|pytam o ciebie|o ciebie pytam)", q):
        selected = "identity"
    if topic in ("languages", "specializations"):
        if "powtarzasz" in q or "powtarzanie" in q:
            selected = "repetition_feedback" if q.startswith(("ale", "tylko")) else "repetition"
        elif re.fullmatch(r"(?:z iloma|ile konkretnie|podaj konkretnie|podaj liczbę|jaka liczba|ile dokładnie)", q):
            selected = "language_number" if topic == "languages" else "specializations"
        elif "ograniczenie" in q and topic == "languages":
            selected = "language_limit"
        elif selected == "languages" and topic == "languages":
            selected = "language_number"
    if selected is None:
        if topic:
            app.store.state(session, STATE, {})
        return None
    if selected in ("languages", "language_number", "language_limit"):
        topic = "languages"
    elif selected in ("repetition", "repetition_feedback"):
        topic = topic or "languages"
    else:
        topic = selected
    app.store.state(session, STATE, {"topic": topic})
    return dict(status="tsi_capability", answer_language="pl", answer=ANSWERS[selected],
                evidence=[dict(source="local_tsi_panel", capability=selected,
                               panel_languages=["pl", "en"], free_conversation_language_count=None)])
