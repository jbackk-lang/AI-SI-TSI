"""Definition syntax spans, without selecting answers or supplying meanings."""
import re

_NATURAL=re.compile(r'(?P<key>[^\W\d_][\w \t-]*?)[ \t]+(?:to|oznacza|means|is)[ \t]+(?P<value>[^.;\r\n]+)',re.IGNORECASE)
_INTRO=re.compile(r'^(?:w tym opisie|w tym źródle|tutaj|in this description|in this source)[ \t]+',re.IGNORECASE)
_COLON=re.compile(r'(?P<key>[^:.;\r\n]+):[ \t]*(?P<value>\S[^\r\n]*)')

def definition_entry_spans(text):
    """Return original character offsets of each explicit key/value relation.

    A heading such as 'Opis:' is not a definition key when its content already
    contains explicit definitions. Contradictory entries remain separate.
    Negated relations are left uninterpreted, rather than becoming positives.
    """
    entries=[];matches=list(_NATURAL.finditer(text))
    for match in matches:
        a,b=match.span('key');intro=_INTRO.match(text[a:b])
        if intro:a+=intro.end()
        while a<b and text[a].isspace():a+=1
        while b>a and text[b-1].isspace():b-=1
        c,d=match.span('value')
        while d>c and text[d-1].isspace():d-=1
        key=text[a:b];value=text[c:d]
        if not key or re.search(r'\b(?:nie|not)\b',key,re.IGNORECASE):continue
        if re.match(r'(?:nie|not)\b',value,re.IGNORECASE):continue
        entries.append(((a,b),(c,d)))
    if matches:return entries
    match=_COLON.fullmatch(text)
    if match:
        a,b=match.span('key');c,d=match.span('value')
        while a<b and text[a].isspace():a+=1
        while b>a and text[b-1].isspace():b-=1
        return [((a,b),(c,d))]
    return []
