"""Select and combine supported local facts in ordinary TSI conversation."""
from functools import lru_cache
import json
import math
import re

from water_answer_model import vector

CHAINS = (
    dict(terms=("para wodna","punkt rosy","skraplanie"),
         facts=("Powietrze stykające się z zimną powierzchnią może ochłodzić się do punktu rosy.",
                "Wtedy część pary wodnej skrapla się na tej powierzchni w postaci kropli.")),
    dict(terms=("drewno roślinne","transpiracja","aparat szparkowy"),
         facts=("Woda z korzeni płynie przez drewno roślinne, czyli ksylem, do liści.",
                "Parowanie wody z liści przez aparaty szparkowe pomaga utrzymać ten przepływ.")),
    dict(terms=("ciśnienie hydrostatyczne","grawitacja","gęstość"),
         facts=("Na większej głębokości nad danym punktem znajduje się wyższy słup wody.",
                "Ciężar tego słupa zwiększa ciśnienie hydrostatyczne. Dla tej samej cieczy w spoczynku przyrost ciśnienia jest proporcjonalny do głębokości.")),
    dict(terms=("lód","gęstość","siła wyporu"),
         facts=("Lód ma mniejszą gęstość niż ciekła woda.",
                "Ciężar wypartej wody może zrównoważyć ciężar lodu, zanim lód zanurzy się całkowicie.")),
)


@lru_cache(maxsize=4)
def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def choose(text, parameters):
    x=vector(text)
    scores=[b+sum(v for v,active in zip(w,x) if active)
            for w,b in zip(parameters["weights"],parameters["bias"])]
    order=sorted(range(len(scores)),key=scores.__getitem__,reverse=True)
    winner,second=order[:2]
    confidence=1/sum(math.exp(s-scores[winner]) for s in scores)
    if winner>=len(CHAINS) or confidence<.64 or scores[winner]-scores[second]<.4:
        return None
    return winner


def reply(root, text, data):
    if data.get("mode","auto")!="auto" or data.get("use_material") or data.get("response_language")=="en":
        return None
    if not re.match(r"\s*(dlaczego|czemu|skąd|jak|w jaki sposób)\b",text,re.I):
        return None
    path=root/"data/rozumowanie-woda.json"
    if not path.is_file():
        return None
    label=choose(text,load(path))
    if label is None:
        return None
    anchors=(
        r"okular|szyb|szklan|szkł|lustr|powierzchni",
        r"roślin|korzen|liści|liść|ksylem",
        r"wod|ciecz|głęboko|nurk",
        r"\b(?:lód|lod\w*|lodzi\w*)\b",
    )
    if not re.search(anchors[label],text,re.I):
        return None
    chain=CHAINS[label]
    return dict(status="local_fact_chain",answer_language="pl",answer=" ".join(chain["facts"]),
                evidence=[dict(source="local_water_lesson",terms=list(chain["terms"]),facts=list(chain["facts"]))])
