"""Compositional rectangular-solid frame; clauses, provenance and explicit ambiguity.

This is a symbolic semantic layer, not unrestricted language understanding.
Whole task sentences are never matched against example templates.
"""
import re
import sympy as s
from physical_units import parse_unit,plain,dim,UnitError
from meaning_lexicon import pattern as word_pattern, explain as explain_words, stats as word_stats

NUM=r'\d{1,9}(?:[.,]\d{1,6})?'
UNIT=r'(?:milimetr\w*|centymetr\w*|decymetr\w*|kilometr\w*|metr\w*|mm|cm|dm|km|m)(?!\w)'
OBJECT=r'\b(?:pudel\w*|pudl\w*|karton\w*|skrzyni\w*|pojemnik\w*|prostopadloscian\w*|szescian\w*)\b'
FACES={'bottom':r'\b(?:dn[oaemiu]*|den(?:ecz)?(?:ko|ka|kiem|ku)|spod\w*|doln\w*\s+podstaw\w*)\b',
       'top':r'\b(?:przykryw\w*|pokryw\w*|wiecz\w*|wiek[oa]|gorn\w*\s+(?:podstaw\w*|scian\w*))\b'}
GOALS={'volume':r'\b(?:objetosc\w*|kubatur\w*)\b','material':r'\b(?:powierzchni\w*|pole\s+(?:calkowit\w*|scian\w*)|ilosc\s+(?:material\w*|kartonu|blachy)|ile\s+(?:material\w*|kartonu|blachy))\b',
       'capacity':r'\b(?:pojemnosc\w*|ile\s+(?:wody|cieczy)|(?:wod\w*|ciecz\w*)\s+.*?zmiesci)\b'}
CORRECTION=r'\b(?:poprawka|jednak|wlasciwie|sprostowanie|koryguje|zamiast|lecz|tylko\s+ze)\b|\bnie\s*[,—–-]\s*'

def fragment(text,start,end):return {'text':text[start:end],'start':start,'end':end}

def polarity(prefix):
    """Negation applies to the predicate, not to the entire task."""
    offset=max(0,len(prefix)-100);prefix=prefix[-100:]
    rules=[(r'nie\s+(?:pomij\w*|pomin\w*|wyklucz\w*|usuw\w*|odrzuc\w*)\s*(?:takze\s*)?$',True),
           (r'nie\s+(?:uwzgledni\w*|licz\w*|dolicz\w*|dod(?:aj|aw)\w*|zawier\w*|ma|bierz\s+pod\s+uwage)\s*$',False),
           (r'nie\s+bez\s*$',True),(r'nie\s+z(?:e)?\s*$',False),
           (r'(?:bez|ani|oprocz|pomij\w*|pomin\w*|wyklucz\w*|usun\w*)\s*$',False),
           (r'(?:z|ze|uwzgledni\w*|dolicz\w*|dodaj\w*|posiad\w*|ma|maj\w*|wlicz\w*|wez\s+pod\s+uwage|bierz\s+pod\s+uwage)\s*$',True)]
    for pattern,value in rules:
        match=re.search(r"\b"+pattern,prefix)
        if match:return value,offset+match.start()
    return None,None

def parse_box(text):
    if not isinstance(text,str) or not 1<=len(text)<=1000:return None
    t=plain(text)
    # Read newly taught names on each request; no stale module-level vocabulary.
    FACES={key:'(?:'+value+'|'+word_pattern(key)+')' for key,value in globals()['FACES'].items()}
    if not re.search(OBJECT,t):return None
    # Preserve existing folded-sheet optimization, which is a different model.
    if re.search(r'arkusz|wycin\w*|zagin\w*|maksym\w*|minimal\w*|najwieksz\w*|najmniejsz\w*',t):return None
    frame={'object':'rectangular_box','dimensions':{},'faces':{'bottom':None,'top':None,'walls':4},'goal':None,'events':[],'issues':[]}
    base={'schema':'tsi.object_frame/1','task_kind':'object_frame','input':text,'frame':frame,'method':'compositional_semantic_frame_and_exact_geometry','learned_language_model':False,'recognized_words':explain_words(text),'vocabulary':word_stats()}
    def issue(message,start=0,end=None,field='description'):
        frame['issues'].append({'field':field,'message':message,**fragment(text,start,len(text) if end is None else end)})
    # Refuse extra physical conditions rather than silently dropping them.
    unsupported=re.search(r'grubosc\w*|otwor\w*|dziur\w*|przegrod\w*|pochyl\w*|trojkat\w*|walec|stozek|podwojn\w*|jedn\w*\s+scian\w*|scian\w*\s+boczn\w*\s+(?:brak|mniej)',t)
    if unsupported:issue('Ten warunek wymaga rozszerzenia modelu bryły; nie został pominięty.',*unsupported.span())
    dimensions=[];consumed=[]
    def length(value,unit,start,end,key):
        try:
            unit=re.sub(r'centymetr\w*','cm',unit);unit=re.sub(r'milimetr\w*','mm',unit);unit=re.sub(r'decymetr\w*','dm',unit);unit=re.sub(r'kilometr\w*','km',unit);unit=re.sub(r'metr\w*','m',unit)
            parsed=parse_unit(unit)
            if parsed.dimensions!=dim(1):raise UnitError(unit,'wymiar musi być długością')
            value=s.Rational(value.replace(',','.'))*parsed.factor
            if value<=0:raise ValueError()
            dimensions.append((key,value,fragment(text,start,end)|{'unit':unit}));consumed.append((start,end))
        except (UnitError,ValueError):issue('Podaj dodatnią długość z jednostką, np. 20 cm.',start,end,key)
    # Numeric tuples are local data phrases, not full sentence patterns.
    triple=rf'(?P<x>{NUM})\s*(?P<ux>{UNIT})?\s*(?:[x×*]|na)\s*(?P<y>{NUM})\s*(?P<uy>{UNIT})?\s*(?:[x×*]|na)\s*(?P<z>{NUM})\s*(?P<uz>{UNIT})'
    tuples=list(re.finditer(triple,t))
    for match in tuples:
        if match.start()>0 and t[match.start()-1]=='-':issue('Wymiary muszą być dodatnie.',*match.span(),'dimensions');continue
        for key,value,unit in [('a',match['x'],match['ux'] or match['uz']),('b',match['y'],match['uy'] or match['uz']),('h',match['z'],match['uz'])]:length(value,unit,*match.span(),key)
    labels={'a':r'(?:dlugosc\w*|bok\s+a|a)', 'b':r'(?:szerokosc\w*|bok\s+b|b)', 'h':r'(?:wysokosc\w*|bok\s+(?:c|h)|h|c)'}
    for key,label in labels.items():
        pattern=rf'\b{label}\s*(?:(?:wynosi|jest\s+rowna|rowna\s+jest|rowna\w*|ma|jest|to)\s*)?[:=]?\s*(?P<v>{NUM})\s*(?P<u>{UNIT})'
        for match in re.finditer(pattern,t):
            if not any(a<=match.start()<b for a,b in consumed):length(match['v'],match['u'],*match.span(),key)
    if re.search(r'\bszescian\w*\b',t):
        frame['object']='cube'
        match=re.search(rf'\b(?:krawedz\w*|bok\w*)\s*(?:wynosi|ma|to|=|:)?\s*(?P<v>{NUM})\s*(?P<u>{UNIT})',t)
        if match and not dimensions:
            for key in ('a','b','h'):length(match['v'],match['u'],*match.span(),key)
    for key,value,evidence in dimensions:
        previous=frame['dimensions'].get(key)
        if previous and previous['metres']!=str(value):issue('Dwa różne wymiary przypisano do tej samej wielkości. Wskaż, który obowiązuje.',evidence['start'],evidence['end'],key)
        frame['dimensions'][key]={'metres':str(value),'evidence':evidence,'unit':evidence['unit']}
    for match in re.finditer(NUM,t):
        if match.start()>0 and (t[match.start()-1].isalpha() or t[match.start()-1]=='^'):continue
        if not any(a<=match.start()<b for a,b in consumed):issue('Ta liczba nie została przypisana do wymiaru. Określ jej znaczenie.',*match.span(),'unassigned_number')
    # Predicate-scoped face conditions, with an explicit revision history.
    conflicted=set()
    for face,pattern in FACES.items():
        previous_end=0
        for match in re.finditer(pattern,t):
            start=max(previous_end,max(t.rfind(mark,0,match.start()) for mark in ('.',';','!','?'))+1)
            prefix=t[start:match.start()];value,operator_start=polarity(prefix)
            if value is None:
                prior=sorted([m for pattern in FACES.values() for m in re.finditer(pattern,prefix)],key=lambda m:m.start())
                if prior and re.fullmatch(r'\s*(?:i|oraz|ani)\s*',prefix[prior[-1].end():]):value,operator_start=polarity(prefix[:prior[-1].start()])
            if value is None:
                issue('Nie określono, czy tę część uwzględnić, czy pominąć.',*match.span(),face);previous_end=match.end();continue
            evidence_start=start+(operator_start or 0)
            correction=bool(re.search(CORRECTION,t[previous_end:match.start()]))
            old=frame['faces'][face]
            event={'field':face,'value':value,'correction':correction,'supersedes':None,**fragment(text,evidence_start,match.end())}
            if old is not None and old!=value:
                if not correction:
                    issue('Sprzeczne warunki tej samej części. Oznacz poprawkę lub wybierz jeden warunek.',evidence_start,match.end(),face);conflicted.add(face)
                else:event['supersedes']=next((i for i in range(len(frame['events'])-1,-1,-1) if frame['events'][i]['field']==face),None)
            frame['faces'][face]=value;frame['events'].append(event);previous_end=match.end()
    for face in conflicted:frame['faces'][face]=None
    closed=re.search(r'\b(?:calkowicie\s+zamkniet\w*|zamkniet\w*\s+(?:pudel\w*|pojemnik\w*|karton\w*)|(?:pudel\w*|pojemnik\w*|karton\w*)\s+zamkniet\w*)',t)
    if closed:
        for face in ('bottom','top'):
            if frame['faces'][face] is False:issue('Opis „zamknięte” jest sprzeczny z brakiem tej ściany. Oznacz poprawkę.',*closed.span(),face)
            elif frame['faces'][face] is None:frame['faces'][face]=True;frame['events'].append({'field':face,'value':True,'correction':False,**fragment(text,*closed.span())})
    goals=[]
    for goal,pattern in GOALS.items():
        for match in re.finditer(pattern,t):
            prefix=t[max(0,match.start()-50):match.start()]
            # Exclude explicitly rejected goals; later contrast introduces a new goal.
            rejected=bool(re.search(r'\bnie\s+(?:(?:licz\w*|oblicz\w*|chce|szukam)\s+)?(?:samej\s+)?$',prefix))
            if not rejected:goals.append((match.start(),goal,match))
    goals.sort()
    if goals:
        active={g for _,g,_ in goals}
        if len(active)>1:
            tail=t[goals[0][0]:goals[-1][0]]
            if re.search(CORRECTION,tail):active={goals[-1][1]}
            else:issue('Opis wskazuje kilka celów. Wybierz objętość, pojemność albo powierzchnię materiału.',goals[0][0],goals[-1][2].end(),'goal')
        frame['goal']=goals[-1][1] if len(active)==1 else None
    else:issue('Czego szukasz: objętości geometrycznej, pojemności na ciecz czy powierzchni materiału?',0,len(text),'goal')
    missing=[key for key in ('a','b','h') if key not in frame['dimensions']]
    if missing:issue('Brak wymiarów: '+', '.join({'a':'długość','b':'szerokość','h':'wysokość'}[key] for key in missing)+'. Podaj każdą długość z jednostką.',0,len(text),'dimensions')
    goal=frame['goal']
    if goal=='material':
        for face in ('bottom','top'):
            if frame['faces'][face] is None:issue('Czy '+('dno' if face=='bottom' else 'pokrywkę')+' uwzględnić w powierzchni materiału?',0,len(text),face)
    if goal=='capacity' and frame['faces']['bottom'] is not True:issue('Pojemność na ciecz wymaga dna. Czy chodzi o geometryczną objętość bryły, czy pojemnik z dnem?',0,len(text),'bottom')
    if frame['issues']:return base|{'status':'needs_clarification','reason':frame['issues'][0]['message'],'equations':[],'solutions':[]}
    a,b,h=[s.Rational(frame['dimensions'][key]['metres']) for key in ('a','b','h')]
    if goal in ('volume','capacity'):
        expression='V = a*b*h';value=a*b*h;check=s.prod([a,b,h]);unit='m³'
    else:
        n=int(frame['faces']['bottom'])+int(frame['faces']['top']);expression=f'S = {n}*a*b + 2*a*h + 2*b*h';value=n*a*b+2*a*h+2*b*h
        check=sum([a*h,a*h,b*h,b*h]+([a*b] if frame['faces']['bottom'] else [])+([a*b] if frame['faces']['top'] else []));unit='m²'
    si_value=value
    common={row['unit'] for row in frame['dimensions'].values()}
    default_unit=('l' if goal=='capacity' else next(iter(common))+('³' if goal=='volume' else '²')) if len(common)==1 else unit
    requested=re.search(r'\b(?:w|na)\s+(litrach|litry|litr|mililitrach|ml|l|cm3|cm\^3|cm³|dm3|dm\^3|dm³|m3|m\^3|m³|cm2|cm\^2|cm²|m2|m\^2|m²)\b',t)
    output=default_unit
    if requested:
        output={'litrach':'l','litry':'l','litr':'l','mililitrach':'ml'}.get(requested[1],requested[1])
    try:
            output_unit=parse_unit(output)
            if output_unit.dimensions!=parse_unit(unit).dimensions:raise UnitError(output,'jednostka wyniku nie pasuje do celu')
            value/=output_unit.factor;unit=output
    except UnitError as error:issue(str(error),*(requested.span() if requested else (0,len(text))),'output_unit')
    if frame['issues']:return base|{'status':'needs_clarification','reason':frame['issues'][0]['message'],'solutions':[]}
    notes=['Wymiary traktowane są jako podane w treści długości geometryczne; bez odejmowania grubości ścian.']
    if goal=='volume' and frame['faces']['bottom'] is False:notes.append('Brak dna nie zmienia objętości geometrycznej a*b*h. Taki obiekt nie utrzymuje samodzielnie cieczy.')
    return base|{'status':'modeled','equations':[expression],'solutions':[{'result':str(s.simplify(value))}],'unit':unit,'verified':s.simplify(check-si_value)==0 and s.simplify(value*output_unit.factor-check)==0,'notes':notes,'scope':'Prostopadłościan lub sześcian; cztery ściany boczne, jawne warunki dna i pokrywki. Kompozycyjna warstwa symboliczna, nie uniwersalny model języka.'}
