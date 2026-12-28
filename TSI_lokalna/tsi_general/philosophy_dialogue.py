"""Polish philosophy dialogue using a trained topic selector and short lessons."""
from curiosity_response import features
from functools import lru_cache
import re

LESSONS={
 'wiedza':('Przekonanie może okazać się prawdziwe przez przypadek. Jeśli zgadniesz, że pociąg się spóźni, trafisz w fakt, ale samo trafienie nie daje podstaw do stwierdzenia, że wiedziałeś o spóźnieniu.','Co w tym przykładzie mogłoby uzasadnić przekonanie?'),
 'etyka':('Można ocenić czyn według skutków, ale także według obowiązków. Gdy kłamstwo ma kogoś ochronić, jedno podejście pyta o przewidywaną szkodę, a drugie o obowiązek prawdomówności.','Który obowiązek albo skutek ma największe znaczenie w tej sytuacji?'),
 'wolnosc':('Są różne rozumienia wolnej woli. Według kompatybilizmu wybór może być wolny mimo wcześniejszych przyczyn, jeśli działasz zgodnie z własnymi racjami i bez przymusu. Inne stanowiska wymagają rzeczywistej możliwości wybrania inaczej.','Czy w Twoim przykładzie istotniejszy jest brak przymusu, czy możliwość wybrania inaczej?'),
 'argument':('Wniosek oceniamy osobno od przesłanek. W rozumowaniu „wszyscy ludzie są śmiertelni, Sokrates jest człowiekiem, więc Sokrates jest śmiertelny” wniosek wynika z przesłanek. Żeby podważyć samą formę argumentu, trzeba pokazać przypadek, w którym przesłanki są prawdziwe, a wniosek fałszywy.','Którą przesłankę w Twoim rozumowaniu chcesz sprawdzić?'),
}
LABELS=(*LESSONS,'inne')

def new_model():
    from torch import nn
    return nn.Sequential(nn.Linear(512,32),nn.ReLU(),nn.Linear(32,len(LABELS)))

@lru_cache(maxsize=1)
def load(path):
    import torch
    model=new_model()
    model.load_state_dict(torch.load(path,map_location='cpu',weights_only=True))
    return model.eval()

def classify(model,text):
    import torch
    with torch.inference_mode():
        confidence,i=model(features(text)).softmax(0).max(0)
    return LABELS[int(i)] if confidence>=.80 else 'inne'

def reply(app,text,data,session):
    if data.get('mode','auto')!='auto' or data.get('response_language','pl')!='pl' or data.get('use_material'):
        return None
    path=app.root/'data/philosophy-009.pt'
    cue=re.match(r'(?is)^\s*(?:filozofia\s*:\s*|porozmawiajmy o filozofii[.!:]\s*)(.+)',text)
    from philosophy_followup import STATE,follow
    from philosophy_reflection import STATE as reflection_state, reply as reflect
    if not cue:
        return reflect(app,text,session) or follow(app,text,session)
    app.store.state(session,STATE,{})
    app.store.state(session,reflection_state,{})
    if not path.is_file():
        return None
    topic=classify(load(path),cue[1])
    if topic not in LESSONS:
        return dict(status='philosophy_clarification',answer_language='pl',answer='Podaj konkretny problem albo argument. Mogę zacząć od wiedzy, etyki, wolnej woli lub poprawności rozumowania.',philosophy_model='009')
    app.store.state(session,STATE,dict(topic=topic))
    answer,question=LESSONS[topic]
    return dict(status='philosophy_dialogue',answer_language='pl',answer=answer,follow_up_question=question,philosophy_model='009',philosophy_topic=topic)
