"""Check the direction of a phase transition described in Polish."""
from functools import lru_cache
import re

PHASES={
 'gaz':r'\b(?:gaz\w*|par[ayęąze])\b',
 'ciecz':r'\b(?:ciecz\w*|ciekł\w*)\b',
 'ciało stałe':r'\b(?:ciał\w*\s+stał\w*|stan\w*\s+stał\w*|lod\w*|lód)\b',
}
TERMS={'topnienie':('ciało stałe','ciecz'),'krzepnięcie':('ciecz','ciało stałe'),
       'skraplanie':('gaz','ciecz'),'parowanie':('ciecz','gaz'),
       'sublimacja':('ciało stałe','gaz'),'resublimacja':('gaz','ciało stałe')}
LABELS=('trafne','niepełne','odwrócone','inne')
PAIR=re.compile(r'\b(?:z|ze)\s+(.+?)\s+\b(?:do|w|we)\s+(.+)',re.I)

def phase(text):
    found=[name for name,pattern in PHASES.items() if re.search(pattern,text,re.I)]
    return found[0] if len(found)==1 else None

def features(term,text):
    import torch
    source,target=TERMS[term]
    match=PAIR.search(text)
    a,b=(phase(x) for x in match.groups()) if match else (None,None)
    seen=[name for name,pattern in PHASES.items() if re.search(pattern,text,re.I)]
    return torch.tensor([a==source,b==target,a==target,b==source,bool(a and b),
                         len(seen)==1,bool(seen)],dtype=torch.float32)

def model():
    from torch import nn
    return nn.Sequential(nn.Linear(7,12),nn.ReLU(),nn.Linear(12,len(LABELS)))

@lru_cache(maxsize=1)
def load(path):
    import torch
    m=model()
    m.load_state_dict(torch.load(path,map_location='cpu',weights_only=True))
    return m.eval()

def assess(m,term,text):
    import torch
    if re.search(r'(?i)\b(?:nie|albo|lub|zamiast)\b',text):
        return 'inne'
    with torch.inference_mode():
        return LABELS[int(m(features(term,text)).argmax())]

def review(app,session,state_key,pending,text,body):
    term=pending['term'].casefold()
    path=app.root/'data/knowledge-phase-018.pt'
    if term not in TERMS or not path.is_file() or '?' in text:
        return None
    source,target=TERMS[term]
    value=body[1].strip() if body else None
    fragment=re.fullmatch(r'(?i)(?:do|w|we)\s+(.+)',text.strip())
    if value is None and pending.get('phase_source') and fragment:
        continuation=text.strip()
        value=pending['phase_source']+' '+continuation[0].lower()+continuation[1:]
    if not value or len(value)>2000:
        return None
    decision=assess(load(path),term,value)
    if decision=='trafne':
        return value
    updated=dict(pending)
    updated.pop('phase_source',None)
    if decision=='niepełne' and re.search(r'(?i)\b(?:z|ze)\s+',value) and phase(value)==source and not PAIR.search(value):
        updated['phase_source']=value.rstrip('.! ')
    app.store.state(session,state_key,updated)
    answer={
        'niepełne':('Jaki jest stan końcowy tej przemiany?' if 'phase_source' in updated else 'Podaj stan początkowy i końcowy przemiany, np. „To przejście z … do …”.'),
        'odwrócone':f'Kierunek jest odwrócony. Stan początkowy to {source}, a końcowy to {target}. Spróbuj ułożyć definicję jeszcze raz.',
        'inne':'Ta odpowiedź nie opisuje tej przemiany. Podaj oba stany albo wpisz „Sprawdź w sieci”.',
    }[decision]
    return dict(status='knowledge_definition_review',answer_language='pl',
                answer=answer,definition_check='018',definition_assessment=decision)
