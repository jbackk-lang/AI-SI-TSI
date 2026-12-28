"""Read the installed, verified WikiMemory snapshot through the panel."""
from functools import lru_cache
import json
import re
import sqlite3
import zlib

from .learned_question import answer
from .search import WikiSearch


class Snapshot(WikiSearch):
    def __init__(self, root):
        self.root = root
        self.shards = 4
        self.conns = []
        try:
            for index in range(self.shards):
                shard = root / f"shard_{index:02}.sqlite"
                self.conns.append(sqlite3.connect(shard.as_uri() + "?mode=ro&immutable=1", uri=True))
        except sqlite3.Error:
            self.close()
            raise

    def lookup(self, qid, pid=None):
        if not re.fullmatch(r"Q[1-9][0-9]*", qid):
            return {"status":"invalid_id"}
        if pid is not None and not re.fullmatch(r"P[1-9][0-9]*", pid):
            return {"status":"invalid_property"}
        db = self.shard(qid)
        entity = db.execute("SELECT label,description,source,revision FROM entities WHERE qid=?", (qid,)).fetchone()
        if entity is None:
            return {"status":"unknown","qid":qid,"statements":[]}
        sql = "SELECT pid,body FROM packed_statements WHERE qid=?"
        rows = db.execute(sql + " AND pid=?", (qid,pid)) if pid else db.execute(sql, (qid,))
        statements = [
            {"property":property_id,"value":json.loads(value),"datatype":datatype,"source":source}
            for property_id,body in rows
            for value,datatype,source in json.loads(zlib.decompress(body))
        ]
        return {
            "status":"found" if statements else "no_statements",
            "qid":qid,"label":entity[0],"description":entity[1],
            "entity_source":entity[2],"revision":entity[3],"statements":statements,
        }

    def close(self):
        for connection in self.conns:
            connection.close()


@lru_cache(maxsize=4)
def parameters(path):
    return json.loads(path.read_text(encoding="utf-8"))


def respond(root, question, language):
    folder = root / "data/wiki_memory_compact"
    english = language == "en"
    messages = {
        "unresolved_entity": ("Nie rozpoznałem jednoznacznie nazwy w lokalnym indeksie Wikidata.", "I could not identify a unique name in the local Wikidata index."),
        "unresolved_property": ("Nie rozpoznałem właściwości. Indeks obsługuje pytania o kraj, miejsce urodzenia, typ encji i stolicę.", "I could not identify the property. This index supports country, birthplace, entity type and capital."),
        "unknown_entity": ("Brakuje tej encji w lokalnej próbce Wikidata.", "This entity is missing from the local Wikidata sample."),
        "unknown_property": ("Lokalna próbka Wikidata nie zawiera tej właściwości dla rozpoznanej encji.", "The local Wikidata sample has no value for this property on the identified entity."),
        "ambiguous": ("Pod tą nazwą są co najmniej dwie encje. Podaj dokładniejszą nazwę.", "This name matches more than one entity. Give a more specific name."),
        "wiki_unavailable": ("Lokalny indeks Wikidata jest niedostępny.", "The local Wikidata index is unavailable."),
    }
    fields = {
        "P17": ("Kraj", "Country"), "P19": ("Miejsce urodzenia", "Birthplace"),
        "P31": ("Typ encji", "Entity type"), "P36": ("Stolica", "Capital"),
    }
    try:
        model = parameters(folder / "question-property-047.json")
        db = Snapshot(folder)
    except (OSError, sqlite3.Error, ValueError):
        return dict(status="wiki_unavailable", answer=messages["wiki_unavailable"][english], answer_language=language)
    try:
        result = answer(db, question, model)
        status = result["status"]
        if status != "found":
            return {**result, "answer":messages[status][english], "answer_language":language}
        key = result["parsed"]
        value_labels = []
        sources = [dict(title=f"Wikidata · {key['label']}", url=f"https://www.wikidata.org/wiki/{result['qid']}#{key['pid']}")]
        for value in result["values"]:
            if not isinstance(value, dict) or "id" not in value:
                value_labels.append(str(value))
                continue
            value_qid = value["id"]
            label = db.lookup(value_qid).get("label") or value_qid
            if label not in value_labels:
                value_labels.append(label)
                sources.append(dict(title=label, url=f"https://www.wikidata.org/wiki/{value_qid}"))
        property_label = fields[key["pid"]][english]
        text = f"{property_label} ({key['label']}): {', '.join(value_labels)}."
        return {**result,"status":"wiki_fact","answer":text,"answer_language":language,"sources":sources}
    finally:
        db.close()
