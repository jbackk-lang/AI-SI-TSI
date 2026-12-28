import hashlib
import json
import math
from pathlib import Path
import re
import unicodedata

SIZE = 512


def vector(text):
    text = unicodedata.normalize("NFC", text.casefold())
    words = re.findall(r"\d+|[^\W\d_]+", text)
    value = [0.0] * SIZE
    for word in words:
        word = "_" + word + "_"
        units = [word] + [word[i:i + n] for n in (2, 3, 4) for i in range(len(word) - n + 1)]
        for unit in units:
            slot = int.from_bytes(hashlib.blake2s(unit.encode(), digest_size=4).digest(), "little") % SIZE
            value[slot] = 1.0
    return value


def confidence(text, parameters):
    features = vector(text)
    logit = parameters["bias"] + sum(w for w, x in zip(parameters["weights"], features) if x)
    return 1 / (1 + math.exp(-max(-40, min(40, logit))))


def assessment(index, text, parameters):
    normalized = text.casefold()
    if re.search(r"\b(?:nie wiem|nie pamiętam|nie jestem pewien|nie jestem pewna)\b", normalized):
        return "uncertain"
    if re.search(r"\bnie\b[^.!?]{1,60}\b(?:lecz|tylko)\b", normalized):
        return "uncertain"
    if index == 3:
        ml = re.findall(r"(?<![\d.,])(\d+)\s*(?:ml\b|mililitr\w*)", normalized)
        if ml:
            if len(set(ml)) != 1:
                return "uncertain"
            return "correct" if ml[0] == "500" else "review"
    score = confidence(text, parameters[index])
    return "correct" if score >= .58 else "review" if score <= .42 else "uncertain"
