"""Compositional, bounded geometry descriptions: fields, units, goals, evidence.

No full-task templates, no unrestricted-language or learned-parser claim.
"""
import re
from physical_units import plain,parse_unit,dim
from geometry_measurements import solve_named,NAMES,FIELDS

VALUE=r'-?(?:(?:\d{1,8}(?:[.,]\d{1,6})?)(?:\s*\*?\s*(?:pi|π))?|pi|π)(?:\s*/\s*\d{1,8})?'
UNIT=r'[a-zA-Zµąćęłńóśźż°]+(?:\^?[23])?(?:\s+kwadratow\w*)?'
SHAPES={'square':r'\bkwadrat(?:u|em|y|ach|ow|owi)?\b','rectangle':r'\bprostokat(?:a|u|em|y|ach|ow|owi)?\b','triangle':r'\btrojkat(?:a|em|y|ach|ow|owi)?\b','circle':r'\b(?:kol[oaue]|kolem|okrag|okreg(?:u|iem|i|ow|ach))\b','trapezoid':r'\btrapez(?:u|em|y|ow|ach)?\b','parallelogram':r'\brownoleglobok(?:u|iem|i|ow|ach)?\b','rhombus':r'\bromb(?:u|em|y|ow|ach)?\b'}
ROLE_PATTERNS={'h':r'wysokosc\w*(?:\s+do\s+(?:tej|podanej|wybranej)\s+podstawy)?','r':r'promien\w*|promieni\w*|r','area':r'pol[eaum]|powierzchni\w*','perimeter':r'obwod\w*|dlugosc\s+(?:okregu|brzegu)','a':r'bok\s+a|podstaw\w*\s+a|pierwsz\w*\s+podstaw\w*|dluzsz\w*\s+podstaw\w*|dlugosc\w*|podstaw\w*|bok\w*|a','b':r'bok\s+b|podstaw\w*\s+b|drug\w*\s+podstaw\w*|krotsz\w*\s+podstaw\w*|szerokosc\w*|b','c':r'bok\s+c|rami\w*\s+c|c','d':r'srednic\w*|bok\s+d|rami\w*\s+d|d'}
GOALS={'area':r'\b(?:pol[eaum]|powierzchni\w*)\b','perimeter':r'\b(?:obwod\w*|dlugosc\s+(?:okregu|brzegu)|ogrodzeni\w*)\b','r':r'\b(?:promien\w*|promieni\w*)\b','d':r'\bsrednic\w*\b','h':r'\bwysokosc\w*\b','a':r'\b(?:bok\w*|dlugosc\w*|podstaw\w*)\b','b':r'\bszerokosc\w*\b'}

def normalize_unit(text):
    text=text.strip();power=bool(re.search(r'kwadratow',text));text=re.sub(r'\s+kwadratow\w*','',text)
    for stem,symbol in [('milimetr','mm'),('centymetr','cm'),('decymetr','dm'),('kilometr','km'),('metr','m')]:
        if re.fullmatch(stem+r'\w*',text):text=symbol;break
    return text+('²' if power else '')

def parse(text):
    if not isinstance(text,str) or not 1<=len(text.strip())<=1000:raise ValueError('Podaj zadanie o długości 1–1000 znaków.')
    t=plain(text).replace('−','-');shapes=[key for key,pattern in SHAPES.items() if re.search(pattern,t)];issues=[];givens={};evidence=[];consumed=[]
    if not shapes and re.search(r'\bprostokatn\w*',t):shapes=['rectangle']
    frame={'shape':shapes[0] if len(shapes)==1 else None,'givens':givens,'targets':[],'evidence':evidence,'issues':issues,'method':'compositional_quantity_parser_not_neural'}
    def problem(message,field='description',start=0,end=None):issues.append({'field':field,'message':message,'text':text[start:len(text) if end is None else end],'start':start,'end':len(text) if end is None else end})
    if len(shapes)!=1:problem('Wskaż jedną figurę: kwadrat, prostokąt, trójkąt, koło, równoległobok, romb albo trapez.','shape');return frame
    shape=shapes[0]
    table=re.search(r'\b(?:uzupelnij|wypelnij)\s+(?:ponizsza\s+)?tabel\w*',t)
    if table:
        problem('Tabela wymaga zachowania wierszy i kolumn. Podaj dane osobno, np. „bok kwadratu 5 cm — oblicz obwód”, albo „obwód kwadratu 32 dm — oblicz bok”.','table_layout',*table.span())
        return frame
    unsupported=re.search(r'otwor\w*|dziur\w*|wyciet\w*|wycin\w*|powieksz\w*|pomniejsz\w*|razy|roznic\w*|wiecej|mniej|(?:wysokosc\w*.*?do\s+boku\s+b)',t)
    if unsupported:problem('Ten dodatkowy warunek wymaga osobnego modelu; nie został pominięty.','condition',*unsupported.span())
    def add(key,value,u,start,end,tail=''):
        item={'value':value.replace(' ',''),'unit':normalize_unit(u)}
        if tail:
            from geometry_measurements import number
            try:
                primary=parse_unit(item['unit']);total=number(item['value'])
                if primary.dimensions!=dim(1):raise ValueError('Zapis złożony wymaga jednostek długości.')
                previous_factor=primary.factor
                for extra in re.finditer(rf'(?P<v>{VALUE})\s*(?P<u>{UNIT})',tail):
                    parsed=parse_unit(normalize_unit(extra['u']))
                    if parsed.dimensions!=primary.dimensions:raise ValueError('Nie można dodawać jednostek różnych wielkości.')
                    if parsed.factor>=previous_factor:raise ValueError('Nie łączę niezależnych wartości w jedną długość. Zapis złożony wymaga kolejno mniejszych jednostek, np. 13 cm 2 mm.')
                    total+=number(extra['v'])*parsed.factor/primary.factor
                    previous_factor=parsed.factor
                item['value']=str(total)
            except ValueError as error:
                problem(str(error),key,start,end);return
        if key in givens:
            try:
                from geometry_measurements import number
                old=givens[key];equal=number(old['value'])*parse_unit(old['unit']).factor==number(item['value'])*parse_unit(item['unit']).factor
            except ValueError:equal=False
            if not equal:problem('Dwie różne wartości dla: '+FIELDS[key]+'. Wskaż właściwą.',key,start,end)
        givens[key]=item;evidence.append({'field':key,'text':text[start:end],'start':start,'end':end});consumed.append((start,end))
    # Local quantity groups, independent of sentence order and surrounding words.
    for count in (4,3,2):
        parts=[rf'(?P<v{i}>{VALUE})\s*(?P<u{i}>{UNIT})?(?P<t{i}>(?:[ \t]+{VALUE}[ \t]*{UNIT})*)' for i in range(count-1)]+[rf'(?P<v{count-1}>{VALUE})\s*(?P<u{count-1}>{UNIT})(?P<t{count-1}>(?:[ \t]+{VALUE}[ \t]*{UNIT})*)']
        pattern=r'\b(?P<label>bok\w*|podstaw\w*|wymiar\w*)\s*(?:o\s+)?(?:(?:podanej\s+)?dlugosci\s*\.?\s*)?[:=]?\s*'+r'\s*(?:i|oraz|na|[x×,;])\s*'.join(parts)
        for match in re.finditer(pattern,t):
            if any(a<=match.start()<b for a,b in consumed):continue
            if match['label'].startswith('podstaw') and count!=2:problem('Trapez ma dwie podstawy. Doprecyzuj przypisanie długości.','a',*match.span());continue
            common=match[f'u{count-1}']
            for i,key in enumerate(('a','b','c','d')[:count]):add(key,match[f'v{i}'],match[f'u{i}'] or common,*match.span(),tail=match[f't{i}'])
    for key in ('h','r','area','perimeter','b','c','d','a'):
        object_phrase=rf'(?:\s+(?:(?:tego|danego|wybranego)\s+)?(?:{SHAPES[shape]}|figury))?'
        pattern=rf'\b(?:{ROLE_PATTERNS[key]})\b{object_phrase}\s*(?:(?:wynosi|ma|jest\s+rowna|rowna\w*|jest|to|(?:podanej\s+)?dlugosci\s*\.?)\s*)?[:=]?\s*(?P<v>{VALUE})\s*(?P<u>{UNIT})(?P<tail>(?:[ \t]+{VALUE}[ \t]*{UNIT})*)'
        for match in re.finditer(pattern,t):
            if any(a<=match.start()<b for a,b in consumed):continue
            add(key,match['v'],match['u'],*match.span(),tail=match['tail'])
    remaining=list(t)
    for a,b in consumed:remaining[a:b]=' '*(b-a)
    remaining=''.join(remaining);goals=[]
    for key,pattern in GOALS.items():
        for match in re.finditer(pattern,remaining):
            prefix=remaining[max(0,match.start()-45):match.start()]
            if re.search(r'\bnie\s+(?:(?:licz\w*|oblicz\w*|szukam)\s*)?$',prefix):continue
            goals.append((match.start(),key,match.end()))
    # Compound "length of circumference" is one goal, not a side request.
    filtered=[]
    for start,key,end in sorted(goals,key=lambda item:(item[0],-(item[2]-item[0]))):
        if any(a<=start<b and old!=key for a,old,b in filtered):continue
        filtered.append((start,key,end))
    targets=list(dict.fromkeys(key for _,key,_ in filtered))
    if len(targets)>2:problem('Wskaż jedną lub dwie szukane wielkości.','goal')
    if not targets:problem('Czego szukasz: pola, obwodu czy konkretnej długości?','goal')
    frame['targets']=targets
    for match in re.finditer(r'-?\d+(?:[.,]\d+)?',t):
        if match.start()>0 and (t[match.start()-1].isalpha() or t[match.start()-1]=='^'):continue
        if not any(a<=match.start()<b for a,b in consumed):problem('Ta liczba nie została przypisana do wielkości. Podaj jej znaczenie.','unassigned_number',*match.span())
    if shape=='circle' and 'area' in targets and re.search(r'\bokrag\b|\bokreg',t) and not re.search(r'\bkol[oaue]\b',t):problem('Okrąg jest brzegiem, a koło obejmuje powierzchnię. Czy chodzi o pole koła?','shape')
    return frame

def run(request):
    text=request.get('text','');frame=parse(text)
    if frame['issues']:return {'status':'needs_clarification','frame':frame,'results':[],'method':frame['method']}
    length_units={item['unit'] for key,item in frame['givens'].items() if key!='area'};base=next(iter(length_units)) if len(length_units)==1 else 'm'
    try:
        if parse_unit(base).dimensions!=dim(1):base='m'
        outputs={key:base+'²' if key=='area' else base for key in frame['targets']}
        for match in re.finditer(r'\bw\s+('+UNIT+r')',plain(text)):
            candidate=normalize_unit(match[1])
            try:parsed=parse_unit(candidate)
            except ValueError:continue
            matching=[key for key in frame['targets'] if parsed.dimensions==dim(2 if key=='area' else 1)]
            if not matching:raise ValueError('Jednostka wyniku nie pasuje do szukanej wielkości: '+candidate)
            for key in matching:outputs[key]=candidate
        outputs.update(request.get('output_units',{}))
        result=solve_named({'shape':frame['shape'],'targets':frame['targets'],'givens':frame['givens'],'output_units':outputs})
    except ValueError as error:return {'status':'needs_clarification','frame':frame,'issues':[{'field':'data','message':str(error)}],'results':[]}
    if result.get('status')=='solved' and re.search(r'\b(?:narysuj|przerysuj|skonstruuj)\b',plain(text)):
        result=result|{'status':'partly_answered','calculation_verified':result.get('verified',False),'verified':False,
          'reason':'Obliczenie zostało sprawdzone. Polecenie narysowania lub konstrukcji figury nie zostało wykonane.',
          'unfulfilled_goals':[{'kind':'drawing','message':'Potrzebny jest także rysunek lub konstrukcja figury.'}]}
    return result|{'frame':frame,'scope':'Parser części składowych siedmiu rodzin figur i nazwanych wielkości. Dokładny solver; brak deklaracji rozumienia dowolnego tekstu.'}
