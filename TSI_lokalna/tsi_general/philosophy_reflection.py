"""Read a reply to the counterexample in the free-will dialogue."""
from functools import lru_cache
from curiosity_response import features

LABELS=('podtrzymuje','zmienia','warunek','inne')
STATE='philosophy_reflection_011'
ANSWERS={
 'przymus':{
  'podtrzymuje':'Podtrzymujesz kryterium braku przymusu. Zgodnie z nim manipulacja może podważać jakość decyzji, a mimo to wybór pozostaje wolny w Twoim rozumieniu. Czy zgodzisz się również wtedy, gdy ktoś celowo ukrył wszystkie pozostałe opcje?',
  'zmienia':'Rozszerzasz kryterium wolności. Brak groźby już nie wystarcza, jeśli ktoś celowo steruje dostępnymi informacjami. Jak odróżnisz manipulację od zwykłego wpływu innych osób?',
  'warunek':'Uzależniasz ocenę od okoliczności. Możemy oddzielić sytuację, w której ktoś podaje własną opinię, od sytuacji, w której celowo ukrywa inne opcje. Która różnica ma dla Ciebie znaczenie?'},
 'alternatywa':{
  'podtrzymuje':'Podtrzymujesz mocniejsze kryterium: inny wybór musiałby być możliwy przy tych samych warunkach. Jeśli determinizm jest prawdziwy, z tych warunków wynika jeden przebieg. Czy odrzucasz determinizm, czy dopuszczasz, że tak rozumianej wolności nie ma?',
  'zmienia':'Dopuszczasz słabszy warunek. Inny wybór mógłby nastąpić przy innych racjach lub okolicznościach. Pytanie brzmi, czy zmiana okoliczności wystarcza, gdy sam wybierający nie mógł jej wywołać.',
  'warunek':'Rozróżniasz przypadki. Doprecyzujmy, które okoliczności wolno zmienić w porównaniu: przekonania osoby, dostępne opcje czy także wszystko, co do decyzji doprowadziło?'},
}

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
    if len(text)>240 or '?' in text:
        return 'inne'
    with torch.inference_mode():
        confidence,index=m(features(text)).softmax(0).max(0)
    return LABELS[int(index)] if confidence>=.80 else 'inne'

def reply(app,text,session):
    state=app.store.state(session,STATE) or {}
    if state.get('stance') not in ANSWERS:
        return None
    app.store.state(session,STATE,{})
    path=app.root/'data/philosophy-reflection-011.pt'
    if not path.is_file():
        return None
    choice=classify(load(path),text)
    answer=ANSWERS[state['stance']].get(choice)
    if answer:
        return dict(status='philosophy_reflection',answer_language='pl',answer=answer,
                    philosophy_model='011',philosophy_revision=choice)
    return None
