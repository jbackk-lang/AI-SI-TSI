"""Procedural requests: keep the subject separate from the requested action."""
import difflib,re

DEFINITION=re.compile(r'(?i)^\s*(?:co (?:to|oznacza|znaczy)|czym jest|what is|define)\b')
NOUNS=('przepis','instrukcja','instrukcję','instrukcje','procedura','procedurę','recipe','instructions','instruction','steps')

def procedure_frame(text):
    raw=text.strip().strip(' ?!.')
    if DEFINITION.match(raw):return None
    # Normalize only a misspelled instruction word, never a factual subject.
    corrections=[]
    matches=list(re.finditer(r'[^\W\d_]+',raw))
    for token in matches[:5]:
        word=token[0].casefold()
        if word not in NOUNS and len(word)>=5:
            near=difflib.get_close_matches(word,NOUNS,n=1,cutoff=.84)
            if near and abs(len(word)-len(near[0]))<=1:
                raw=raw[:token.start()]+near[0]+raw[token.end():]
                corrections.append(dict(original=token[0],normalized=near[0]));break
    nouns=r'(przepis|instrukcj[ęae]|procedur[ęa]|recipe|instructions?|steps)'
    command=r'(?:(?:proszę|prosze|please)\s+)?(?:(?:napisz|podaj|przygotuj|pokaż|pokaz|daj|write|give|show|provide)\s+(?:(?:mi|me)\s+)?(?:(?:a|an|the)\s+)?)?'
    canonical=re.fullmatch(r'(.+?)\s+(przepis|recipe|instructions|instrukcja krok po kroku)',raw,re.I)
    match=re.fullmatch(command+nouns+r'\s+(?:(?:na|do|of|for|to)\s+)?(.+)',raw,re.I)
    if canonical:
        subject,noun=canonical.groups();kind='recipe' if noun.casefold() in ('przepis','recipe') else 'procedure'
    elif match:
        noun,subject=match.groups();kind='recipe' if noun.casefold() in ('przepis','recipe') else 'procedure'
    else:
        prefix=re.match(r'(?i)^(?:jak\s+|how\s+to\s+)',raw)
        if not prefix:return None
        remainder=re.sub(r'(?i)^(?:się|sie)\s+','',raw[prefix.end():])
        match=re.fullmatch(r'([^\W\d_]+)\s+(.+)',remainder)
        if not match:return None
        verb,subject=match.groups();verb=verb.casefold()
        if verb.startswith(('nazyw','wygląd','wyglad','czuj','miew','dział','dzial')):return None
        # Polish infinitives, reflexive instructions and English "how to".
        if not (raw.casefold().startswith(('how to ','jak się ','jak sie ')) or verb.endswith(('ć','c','uje','dza'))):return None
        kind='procedure'
    subject=subject.strip(' ?!.,:')
    if not subject or len(subject)>300:return None
    english=bool(re.search(r'(?i)^(?:please\s+)?(?:how to|write|give|show|provide|recipe|instructions?|steps)\b',raw))
    query=subject+(' recipe' if kind=='recipe' and english else ' przepis' if kind=='recipe' else ' instructions' if english else ' instrukcja krok po kroku')
    return dict(intent='procedure',subject=subject,query=query,kind=kind,corrections=corrections,source='explicit_procedural_grammar')
