"""Recognize explicit requests for a tool from ordinary chat."""
import re

COMMANDS = {
    "policz": "math", "oblicz": "math", "kalkulator": "scientific",
    "zadanie": "story", "kod": "code", "przykład kodu": "code",
    "relacje": "graph", "przeanalizuj zdanie": "language", "analiza zdania": "language",
    "przeanalizuj sygnał": "signals", "sygnał": "signals",
    "zapamiętaj": "remember", "zapamietaj": "remember", "przypomnij": "memory",
    "pamięć": "memory", "daty": "dates", "źródło": "source", "zrodlo": "source",
    "udostępnij ścieżkę": "register", "udostępnij plik": "register",
    "odczytaj plik": "read", "lista plików": "files",
}


def resolve(text):
    head, sep, tail = text.partition(":")
    if sep:
        mode = COMMANDS.get(head.strip().casefold())
        if mode and tail.strip():
            return mode, tail.strip()
    if re.fullmatch(r"(?:pokaż |podaj )?(?:listę|lista) udostępnionych plików[.?!]?", text.strip(), re.I):
        return "files", ""
    return None
