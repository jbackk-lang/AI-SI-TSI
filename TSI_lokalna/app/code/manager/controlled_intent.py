"""Bounded Polish command parser. Explicit rules, not a learned TSI model.

Unknown clauses and unresolved scope cause clarification. Never execute a
neural guess as a fallback. Expression remains a separate argument.
"""
import re
import unicodedata

def normalize(text):
    text=text.lower().replace('ł','l')
    return ''.join(c for c in unicodedata.normalize('NFKD',text) if not unicodedata.combining(c))

SOLVE=r'\b(?:rozwiaz\w*|pierwiast\w*|zer\w*|niewiadom\w*|wartosci x)\b'
PLOT=r'\b(?:wykres\w*|rysun\w*|rysow\w*|rysuj\w*|narys\w*|grafik\w*|graficzn\w*|krzyw\w*|obraz\w*)\b'
OUTSIDE=r'\b(?:wyslij|przeslij|mail\w*|poczt\w*|usun\w*|plik\w*|pochodn\w*|calk\w*|rozniczk\w*|uklad\w*|sprzedaz\w*|pogod\w*|kup\w*|bilet\w*|wiersz\w*|przetlumacz\w*|opublikuj\w*|internet\w*)\b'

def parse_intent(text):
    decisions={}
    def answer(intent,reason):
        executable=intent in ('solve','solve_plot','plot')
        vector=[(1 if decisions[k] else -1) if k in decisions else 0 for k in ('solve','plot')]
        return dict(intent=intent,reason=reason,parser='controlled_polish_v1',action_axes=['solve','plot'],action_vector=vector,action_target_valid=executable,status_vector=[int(executable),int(intent=='clarify'),int(intent=='unsupported')])
    if not isinstance(text,str) or not text.strip() or len(text)>256:
        return answer('clarify','Podaj krótkie polecenie oraz osobno wyrażenie.')
    s=normalize(text)
    if re.search(OUTSIDE,s):return answer('unsupported','Polecenie wykracza poza rozwiązanie równania i wykres funkcji.')
    if re.search(r'\b(?:czy|moze|chyba|nie wiem|nie ustal|nie wybral|zamiast|zmienilem zdanie|nie tylko|nie chc[eę] samych|nie pomijaj)\b',s):
        return answer('clarify','Potwierdź cel: rozwiązanie, wykres czy oba?')
    # Only explicit, supported request constructions are accepted.
    if not re.search(r'\b(?:rozwiaz\w*|wyznacz\w*|znajdz\w*|oblicz\w*|podaj\w*|pokaz\w*|narys\w*|rysuj\w*|chce|potrzebuje|prosze|interesuje|zalezy|pomin\w*)\b',s):
        return answer('clarify','Wybierz rozwiązanie, wykres lub oba.')
    decisions={}
    clauses=re.split(r'[,;.!?]|\b(?:tylko|ale|oraz|wraz z|razem z|takze|rowniez|a nie|a|i)\b',s)
    for clause in clauses:
        clause=clause.strip()
        if not clause:continue
        # "bez" governs only its following complement, not the preceding goal.
        parts=re.split(r'\bbez\b',clause)
        for j,part in enumerate(parts):
            kinds=[k for k,p in [('solve',SOLVE),('plot',PLOT)] if re.search(p,part)]
            if not kinds:continue
            negative=j>0 or bool(re.search(r'\b(?:nie|pomin\w*)\b',part))
            # Negation over two action kinds has unclear scope in this grammar.
            if negative and len(kinds)>1:return answer('clarify','Przeczenie wymaga doprecyzowania celu.')
            for kind in kinds:
                value=not negative
                if kind in decisions and decisions[kind]!=value:
                    return answer('clarify','Sprzeczne wskazania celu; potwierdź końcowy wybór.')
                decisions[kind]=value
    active={k for k,v in decisions.items() if v}
    if active=={'solve','plot'}:return answer('solve_plot','Dwa jawnie wskazane działania.')
    if active:return answer(next(iter(active)),'Jawne działanie z uwzględnieniem przeczenia.')
    return answer('clarify','Brakuje jednoznacznego dodatniego celu.')
