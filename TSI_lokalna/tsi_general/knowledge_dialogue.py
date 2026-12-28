"""Learn a user-provided definition through the existing local dictionary."""
from functools import lru_cache
import re
from curiosity_response import features

LABELS=('definition','uncertain','other')
STATE='knowledge_dialogue_012'
START=re.compile(
    r'^\s*(?:uzupełnij wiedzę o|nie znam znaczenia(?: hasła| słowa| pojęcia)?|'
    r'nie wiem, co oznacza(?: hasło| słowo| pojęcie)?)\s+'
    r'[„"]?([\w -]{2,80})[”"]?[.!?]?$',re.I)


def model():
    from torch import nn
    return nn.Sequential(nn.Linear(512,24),nn.ReLU(),nn.Linear(24,len(LABELS)))


@lru_cache(maxsize=1)
def load(path):
    import torch
    m=model()
    m.load_state_dict(torch.load(path,map_location='cpu',weights_only=True))
    return m.eval()


def classify(m,text):
    import torch
    with torch.inference_mode():
        confidence,index=m(features(text[:240])).softmax(0).max(0)
    return LABELS[int(index)] if confidence>=.80 else 'other'


def online_reply(app,session,pending,command):
    from tsi_teacher.service import TeacherService
    teacher=getattr(app,'_teacher_service',None)
    if teacher is None:
        teacher=app._teacher_service=TeacherService(app.root,gate=app.evidence_gate)
    if not teacher.config()['online']:
        return dict(status='knowledge_offline',answer_language='pl',
                    answer='Włącz dostęp do internetu w „Ustawieniach AI i źródeł”, a potem ponów polecenie.')
    term=pending['term']
    if command!='sprawdź w wikipedii':
        buffer=app.lexicon().buffer
        profile=pending['profile']
        entry=buffer.add(profile,term,context='Hasło z dialogu uzupełniania wiedzy.')
        teacher.stage('online')
        rows=buffer.check_online(profile,entry)['entries']
        row=next((item for item in rows if item['id']==entry),None)
        if row and not row['error'] and row['candidates']:
            choices=row['candidates'][:10]
            app.store.state(session,STATE,dict(pending,entry=entry,candidate_ids=[c['id'] for c in choices]))
            lines=[f"{i}. "+'; '.join(c['glosses']) for i,c in enumerate(choices,1)]
            return dict(status='knowledge_online_choices',answer_language='pl',
                        answer='Wikisłownik znalazł następujące znaczenia. Wpisz numer, aby zapisać wybrane.\n'+'\n'.join(lines),
                        sources=[dict(title='Wikisłownik',url=choices[0]['source'])])
    routes=[('wikipedia',teacher.wiki)]
    if command!='sprawdź w wikipedii':
        routes.append(('search',teacher.search))
    for name,lookup in routes:
        teacher.stage(name)
        try:
            result=lookup(term,'pl')
        except (OSError,ValueError,TypeError,KeyError):
            continue
        if result:
            return dict(result,status='knowledge_online_sources',answer_language='pl')
    return dict(status='knowledge_online_unavailable',answer_language='pl',
                answer='Nie udało się znaleźć pasującego źródła. Możesz podać definicję, zaczynając od „To…”.')


def ratio_review(app,session,pending,text,body):
    from definition_check import REFERENCES,assess,load as load_ratio
    spec=REFERENCES.get(pending['term'].casefold())
    path=app.root/'data/knowledge-definition-017.pt'
    if not spec or not path.is_file() or '?' in text:
        return None
    value=body[1].strip() if body else None
    if value is None and re.fullmatch(r'(?is)przez\s+.+?\s+dzielimy\s+.+',text.strip()):
        value=text.strip()
    if value is None and pending.get('missing_denominator'):
        supplied=re.fullmatch(r'(?i)przez\s+([^.!?]+)[.!]?',text.strip())
        if supplied and re.fullmatch(spec[1],supplied[1].strip(),re.I):
            value='W tym ilorazie dzielimy '+spec[2]+' przez '+supplied[1].strip()+'.'
    if value is None or len(value)>2000:
        return None
    decision=assess(load_ratio(path),spec,value)
    if re.search(r'(?i)\b(?:nie|ani|zamiast)\b',value):
        decision='inne'
    if decision=='trafne':
        return value
    new_state=dict(pending)
    new_state.pop('missing_denominator',None)
    if decision=='niepełne' and re.fullmatch(spec[0],value.strip(' .!'),re.I):
        new_state['missing_denominator']=value.strip(' .!')
    app.store.state(session,STATE,new_state)
    prompts={
        'odwrócone':f'Kolejność jest odwrócona. W tym ilorazie dzielimy {spec[2]} przez {spec[3]}. Podaj poprawioną definicję lub wpisz „Sprawdź w sieci”.',
        'niepełne':f'Brakuje pełnej zależności. Przez co dzielimy {spec[2]}?',
        'inne':'Ta odpowiedź nie podaje potrzebnej zależności. Podaj pełną definicję lub wpisz „Sprawdź w sieci”.',
    }
    answer=prompts[decision]
    if decision=='niepełne' and re.search(r'(?i)\b(?:razy|pomnożon\w*)\b',value):
        answer=f'Tu potrzebne jest dzielenie. Przez co dzielimy {spec[2]}?'
    return dict(status='knowledge_definition_review',answer_language='pl',
                answer=answer,definition_check='017',definition_assessment=decision)


def reply(app,text,data,session):
    if data.get('mode','auto')!='auto' or data.get('response_language','pl')!='pl' or data.get('use_material'):
        return None
    path=app.root/'data/knowledge-dialogue-015.pt'
    if not path.is_file():
        return None
    profile=data['_memory_profile']
    requested=START.fullmatch(text.strip())
    if requested:
        term=requested[1].strip()
        if len(term)<2:
            return None
        buffer=app.lexicon().buffer
        selected=buffer.selected_for(profile,term)
        if selected:
            app.store.state(session,STATE,{})
            answer='W Twoim słowniku zapisano: '+'; '.join(selected['meaning']['glosses'])
            return dict(status='knowledge_recalled',answer_language='pl',answer=answer)
        if not text.lstrip().casefold().startswith('uzupełnij wiedzę o'):
            known=app.lexicon().course_definitions().get(term.casefold())
            if known:
                app.store.state(session,STATE,{})
                return dict(status='knowledge_recalled',answer_language='pl',answer=known)
        app.store.state(session,STATE,dict(term=term,profile=profile))
        return dict(status='knowledge_question',answer_language='pl',
                    answer='Uzupełnijmy znaczenie tego hasła.',
                    follow_up_question=f'Co oznacza „{term}”? Podaj definicję („To …”) albo napisz „Sprawdź w sieci” lub „Sprawdź w Wikipedii”.')
    lookup=re.fullmatch(r'(?is)(?:co to jest|co oznacza|czym jest)\s+([\w -]{2,80})[?.!]?',text.strip())
    if lookup:
        selected=app.lexicon().buffer.selected_for(profile,lookup[1].strip())
        if selected:
            answer='W Twoim słowniku zapisano: '+'; '.join(selected['meaning']['glosses'])
            return dict(status='knowledge_recalled',answer_language='pl',answer=answer)
    pending=app.store.state(session,STATE) or {}
    if pending.get('profile')!=profile:
        return None
    term=pending['term']
    command=text.strip().casefold().rstrip('.!')
    if command in ('sprawdź w sieci','sprawdź w internecie','sprawdź w wikipedii','wyszukaj w sieci'):
        return online_reply(app,session,pending,command)
    if pending.get('candidate_ids') and re.fullmatch(r'\d{1,2}',command):
        index=int(command)-1
        if not 0<=index<len(pending['candidate_ids']):
            return dict(status='knowledge_choice_invalid',answer_language='pl',answer='Wpisz numer z listy znalezionych znaczeń.')
        app.lexicon().buffer.choose(profile,pending['entry'],pending['candidate_ids'][index])
        app.store.state(session,STATE,{})
        return dict(status='knowledge_saved',answer_language='pl',answer=f'Zapisałem wybrane znaczenie hasła „{term}” wraz ze źródłem.')
    body=re.fullmatch(r'(?is)(?:'+re.escape(term)+r'\s+)?(?:to|oznacza)\s+(.+)',text.strip())
    action=classify(load(path),text)
    app.store.state(session,STATE,{})
    explicit_uncertainty=re.search(r'(?i)\b(?:przypuszczeni\w*|bez weryfikacji|nie zweryfikowałem|nie zweryfikowałam)\b',text)
    if action=='uncertain' or explicit_uncertainty:
        return dict(status='knowledge_open',answer_language='pl',answer='Zostawiam to hasło otwarte. Możesz wrócić z definicją, gdy ją ustalisz.',knowledge_model='015')
    from phase_definition import review as phase_review
    reviewed=phase_review(app,session,STATE,pending,text,body)
    if reviewed is None:
        reviewed=ratio_review(app,session,pending,text,body)
    if isinstance(reviewed,dict):
        return reviewed
    if reviewed is None and (not body or action!='definition' or '?' in text or not 5<=len(body[1])<=2000):
        return None
    buffer=app.lexicon().buffer
    buffer.manage(profile,dict(action='add',word=term,definition=reviewed if reviewed is not None else body[1].strip(),context='Definicja podana przez rozmówcę.'))
    return dict(status='knowledge_saved',answer_language='pl',
                answer=f'Zapisałem Twoją definicję hasła „{term}” w słowniku.',
                knowledge_model='015')
