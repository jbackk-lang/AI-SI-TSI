"""Local explanations and unit calculations for the water lesson."""
from decimal import Decimal
from functools import lru_cache
import json
import re
import unicodedata

NUMBER = r"(\d{1,6}(?:[,.]\d{1,4})?)"
PERCENT = re.compile(rf"ile (?:to )?mililitrów (?:to|stanowi) {NUMBER}\s*(?:%|procent) (?:z )?{NUMBER}\s*(?:l|litr|litra|litry|litrów)(?: wody)?")
LITRES = re.compile(rf"ile mililitrów (?:to|ma) {NUMBER}\s*(?:l|litr|litra|litry|litrów)(?: wody)?")


def normalize(text):
    text = unicodedata.normalize("NFC", text.casefold())
    return " ".join(text.strip().rstrip("?.!").split())


@lru_cache(maxsize=4)
def explanations(path):
    if not path.is_file():
        return {}
    rows = json.loads(path.read_text(encoding="utf-8-sig"))
    return {normalize(question): row for row in rows for question in (row["question"], *row["aliases"])}


def display(number):
    return format(number.normalize(), "f").replace(".", ",")


def reply(root, text, data):
    if data.get("mode", "auto") != "auto" or data.get("use_material") or data.get("response_language") == "en":
        return None
    question = normalize(text)
    match = PERCENT.fullmatch(question)
    if match:
        percent, litres = (Decimal(x.replace(",", ".")) for x in match.groups())
        total = litres * 1000
        result = total * percent / 100
        answer = f"Objętość początkowa to {display(total)} ml. Po pomnożeniu przez {display(percent)}/100 otrzymujemy {display(result)} ml."
        return dict(status="water_calculation", answer_language="pl", answer=answer,
                    evidence=[dict(rule="l_to_ml_and_percent", litres=str(litres), percent=str(percent), result_ml=str(result))])
    match = LITRES.fullmatch(question)
    if match:
        litres = Decimal(match[1].replace(",", "."))
        result = litres * 1000
        answer = f"Jeden litr to 1000 ml. Podana objętość to {display(litres)} l, czyli {display(result)} ml."
        return dict(status="water_calculation", answer_language="pl", answer=answer,
                    evidence=[dict(rule="l_to_ml", litres=str(litres), result_ml=str(result))])
    row = explanations(root / "data/powiazania-wody.json").get(question)
    if row:
        return dict(status="water_explanation", answer_language="pl", answer=row["answer"],
                    evidence=[dict(source="local_water_lesson", question=row["question"], terms=row["terms"])])
    return None

