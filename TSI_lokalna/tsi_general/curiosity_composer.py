"""Compose a clarification from a user-supplied clause."""
from functools import lru_cache
import hashlib
import re

KINDS = ('none', 'whether', 'where', 'when', 'why')
CUES = {'czy':'whether', 'gdzie':'where', 'kiedy':'when', 'dlaczego':'why'}
PATTERN = re.compile(r'\b(czy|gdzie|kiedy|dlaczego)\s+([^.!?;\n]+)', re.I)
STATE = 'curiosity_question_007'


def features(prefix, cue):
    import torch
    clean = ' '.join(prefix.casefold().split())[-160:]
    v = torch.zeros(260)
    for n in (2, 3, 4):
        for start in range(len(clean)-n+1):
            key = hashlib.blake2s(clean[start:start+n].encode(),digest_size=2).digest()
            v[int.from_bytes(key,'little') % 256] += 1
    v[:256] = torch.nn.functional.normalize(v[:256],dim=0)
    v[256 + list(CUES).index(cue)] = 1
    return v


def new_model():
    from torch import nn
    return nn.Sequential(nn.Linear(260,32),nn.ReLU(),nn.Linear(32,len(KINDS)))


@lru_cache(maxsize=1)
def load_model(path):
    import torch
    model = new_model()
    model.load_state_dict(torch.load(path,map_location='cpu',weights_only=True))
    return model.eval()


def compose(model, text):
    import torch
    match = PATTERN.search(text)
    if match is None:
        return None
    cue = match[1].casefold()
    prefix = text[:match.start()].split('\n')[-1]
    if not prefix.strip(' ,.') or text.rstrip().endswith('?'):
        return None
    clause = match[2].strip(' ,')
    if not 2 <= len(clause.split()) <= 18:
        return None
    with torch.inference_mode():
        prediction = KINDS[int(model(features(prefix,cue)).argmax())]
    if prediction != CUES[cue]:
        return None
    return cue.capitalize()+' '+clause+'?', cue


def reply(app,text,data,session):
    if data.get('mode','auto') != 'auto' or data.get('use_material') or data.get('response_language') == 'en':
        return None
    pending = app.store.state(session,STATE) or {}
    correction = re.match(r"(?i)^(?:pomyłka|poprawka)\s*[,.:]\s*(.+)$",text.strip())
    previous = app.store.state(session,STATE+'_last') if correction and not pending else None
    if previous and previous.get('cue')=='czy':
        pending = previous
    if pending:
        app.store.state(session,STATE,{})
        response_path=app.root/'data/curiosity-response-008.pt'
        if pending['cue']=='czy' and response_path.is_file():
            from curiosity_response import classify,load_model as load_response
            value=(correction[1] if correction else text).strip()
            action=classify(load_response(response_path),value)
            messages={
                'yes':'Uwzględniam Twoje potwierdzenie.',
                'no':'Uwzględniam Twoje zaprzeczenie.',
                'uncertain':'Zostawiam sprawę otwartą. Możemy wrócić do niej, gdy pojawi się pewniejsza obserwacja.',
                'unavailable':'Zostawiam sprawę otwartą. Możemy poszukać innej obserwacji, którą da się sprawdzić.',
            }
            if action in messages:
                observation=dict(question=pending['question'],cue='czy',answer=value,source='user',assessment=action)
                if correction and previous:
                    observation['replaces']=previous['answer']
                app.store.state(session,STATE+'_last',observation)
                return dict(status='curiosity_observation',answer_language='pl',
                            answer=messages[action],observation=observation,
                            question_composer='007',response_model='008')
    path=app.root/'data/curiosity-composer-007.pt'
    if not path.is_file() or not PATTERN.search(text):
        return None
    result=compose(load_model(path),text)
    if result is None:
        return None
    question,cue=result
    app.store.state(session,STATE,dict(question=question,cue=cue))
    return dict(status='curiosity_composed_question',answer_language='pl',
                answer='Dopytam o brakującą informację.',follow_up_question=question,
                question_composer='007')
