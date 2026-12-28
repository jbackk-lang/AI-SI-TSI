"""Continue a philosophy exchange using the interlocutor's stated reason."""
from functools import lru_cache
from curiosity_response import features

STANCES=('przymus','alternatywa','skutki','obowiązek','dowód','trafienie','przesłanka','wniosek','inne')
STATE='philosophy_dialogue_010'
TOPICS={
 'wolnosc':{
 'przymus':('Jeśli ważny jest brak przymusu, Twój argument jest bliski kompatybilizmowi. Trudniejszy przypadek to wybór dokonany po celowej manipulacji: nikt nie grozi, ale ktoś ukształtował dostępne informacje.','Czy manipulacja ogranicza wolność podobnie jak przymus?'),
 'alternatywa':('Jeśli konieczna jest możliwość wybrania inaczej, pytanie brzmi, czy musiałoby to być możliwe przy dokładnie tych samych warunkach. Samo to, że wynik byłby inny przy zmianie okoliczności, jest słabszym warunkiem.','Której z tych dwóch możliwości wymagasz?')},
 'etyka':{
 'skutki':('Jeśli rozstrzygasz po skutkach, trzeba uwzględnić także ryzyko pomyłki i długoterminowe skutki dla zaufania. Dobra intencja sama nie ustala tych skutków.','Co byś wybrał, gdy szansa uniknięcia szkody jest mała?'),
 'obowiązek':('Jeśli podstawą są obowiązki, mogą zderzyć się prawdomówność i ochrona osoby przed krzywdą. Samo wskazanie jednego obowiązku nie wyjaśnia jeszcze, któremu dać pierwszeństwo.','Co przesądza o pierwszeństwie w tym przypadku?')},
 'wiedza':{
 'dowód':('Dobre uzasadnienie zwykle zwiększa wiarygodność przekonania. Zegarek, który stoi, może przypadkiem pokazać właściwą godzinę. Wskazówka wygląda wtedy jak dowód, ale jej związek z prawdą jest przypadkowy.','Co odróżniałoby w tej sytuacji wiarygodny zegarek od zepsutego?'),
 'trafienie':('Trafne zgadnięcie daje prawdziwe przekonanie. Jeśli uznasz każde trafienie za wiedzę, musisz też uznać, że osoba losująca odpowiedź wiedziała za każdym razem, gdy wylosowała poprawną.','Czy w obu przypadkach chcesz użyć słowa „wiedza” tak samo?')},
 'argument':{
 'przesłanka':('Podważenie przesłanki osłabia argument, nawet jeśli jego forma jest poprawna. Warto oddzielić pytanie o prawdziwość tej przesłanki od pytania, co z niej wynika.','Która konkretna przesłanka budzi wątpliwość?'),
 'wniosek':('Jeśli kwestionujesz przejście do wniosku, poszukaj przypadku, w którym wszystkie przesłanki są prawdziwe, a wniosek fałszywy. Jeden taki przypadek wystarcza, by wykazać, że wniosek nie wynika logicznie.','Jaki przypadek mógłby spełnić te warunki?')},
}

def new_model():
    from torch import nn
    return nn.Sequential(nn.Linear(512,32),nn.ReLU(),nn.Linear(32,len(STANCES)))

@lru_cache(maxsize=1)
def load(path):
    import torch
    model=new_model()
    model.load_state_dict(torch.load(path,map_location='cpu',weights_only=True))
    return model.eval()

def select(model,topic,text):
    import torch
    with torch.inference_mode():
        conf,i=model(features(text)).softmax(0).max(0)
    stance=STANCES[int(i)]
    return stance if conf>=.77 and stance in TOPICS[topic] else None

def follow(app,text,session):
    state=app.store.state(session,STATE) or {}
    topic=state.get('topic')
    if topic not in TOPICS:
        return None
    app.store.state(session,STATE,{})
    path=app.root/'data/philosophy-followup-010.pt'
    if not path.is_file() or len(text)>260 or '?' in text:
        return None
    stance=select(load(path),topic,text)
    if not stance:
        return None
    if topic=='wolnosc':
        from philosophy_reflection import STATE as reflection_state
        app.store.state(session,reflection_state,dict(stance=stance))
    answer,question=TOPICS[topic][stance]
    return dict(status='philosophy_argument',answer_language='pl',answer=answer,
                follow_up_question=question,philosophy_model='010',philosophy_stance=stance)
