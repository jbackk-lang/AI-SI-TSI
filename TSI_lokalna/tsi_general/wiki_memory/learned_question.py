"""Resolve a Wikidata entity from the index and classify the surrounding question."""
import hashlib
import math
import re
import unicodedata

SIZE = 1024
PROPERTIES = ("P17", "P19", "P31", "P36", None)
WORDS = re.compile(r"[^\W_]+(?:[-’'][^\W_]+)*", re.UNICODE)


def vector(text):
    text = unicodedata.normalize("NFC", text.casefold())
    words = WORDS.findall(text)
    features = [0.] * SIZE
    units = words + [a + " " + b for a,b in zip(words, words[1:])]
    for word in words:
        padded = "_" + word + "_"
        units.extend(padded[i:i+n] for n in (3,4) for i in range(len(padded)-n+1))
    for unit in units:
        slot = int.from_bytes(hashlib.blake2s(unit.encode(),digest_size=4).digest(),"little") % SIZE
        features[slot] = 1.
    return features


def entity(db, text):
    words = list(WORDS.finditer(text))
    if not 2 <= len(words) <= 40:
        return None
    for width in range(min(len(words)-1,12),0,-1):
        candidates = []
        for i in range(len(words)-width+1):
            start,end = words[i].start(),words[i+width-1].end()
            name=text[start:end]
            if end<len(text) and text[end]=="." and text[end+1:end+2] in ("?","!",'"','”'):
                variants=(name+".",name)
            else:
                variants=(name,)
            for label in variants:
                hits=db.search(label)
                if hits:
                    candidates.append((hits[0]["score"],start,start+len(label),label))
                    break
        if candidates:
            best=max(item[0] for item in candidates)
            choices=[item for item in candidates if item[0]==best]
            if len(choices)==1:
                _,start,end,label=choices[0]
                return label,text[:start]+" ENTITY "+text[end:]
            return None
    return None


def predict(masked, parameters):
    x=vector(masked)
    scores=[b+sum(w for w,v in zip(row,x) if v) for row,b in zip(parameters["weights"],parameters["bias"])]
    order=sorted(range(len(scores)),key=scores.__getitem__,reverse=True)
    top=order[0]
    confidence=1/sum(math.exp(score-scores[top]) for score in scores)
    if confidence<.52 or scores[top]-scores[order[1]]<.2:
        return None
    return PROPERTIES[top]


def answer(db, text, parameters):
    hit=entity(db,text)
    if not hit:
        return dict(status="unresolved_entity",evidence=[])
    label,masked=hit
    pid=predict(masked,parameters)
    if not pid:
        return dict(status="unresolved_property",evidence=[],parsed={"label":label,"pid":None})
    return dict(db.answer(label,pid),parsed={"label":label,"pid":pid})
