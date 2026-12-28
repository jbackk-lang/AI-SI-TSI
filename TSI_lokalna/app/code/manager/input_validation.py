"""Positioned input diagnostics. Offsets are zero-based, end-exclusive."""
import ast
import json
import re

class InputError(ValueError):
    def __init__(self,field,text,start,end,message,hint):
        self.diagnostic={'field':field,'start':max(0,start),'end':max(start,end),'message':message,'hint':hint,
                         'line':text.count('\n',0,start)+1,'column':start-text.rfind('\n',0,start)}
        super().__init__(message)

def fail(field,text,start,message,hint,end=None):
    raise InputError(field,text,start,start+1 if end is None else end,message,hint)

def math_input(text,field='expression',equation=False):
    if not isinstance(text,str):fail(field,'',0,'Wymagany zapis tekstowy.','Wpisz wyrażenie.')
    if not text.strip():fail(field,text,0,'Brakuje wyrażenia.','Wpisz np. x^2 + 2*x.')
    if len(text)>512:fail(field,text,512,'Wyrażenie jest za długie.','Skróć zapis do 512 znaków.')
    stack=[];pairs={')':'(',']':'[','}':'{'}
    for i,c in enumerate(text):
        if c in '([{':stack.append((c,i))
        elif c in ')]}':
            if not stack:fail(field,text,i,f'Nadmiarowy nawias {c}.','Usuń ten nawias lub dodaj odpowiadający nawias otwierający.')
            opening,pos=stack.pop()
            if pairs[c]!=opening:fail(field,text,i,f'Nawias {c} nie pasuje do {opening} na pozycji {pos+1}.',f'Zamknij nawias znakiem {dict(zip("([{",")]}") )[opening]}.')
    if stack:
        opening,pos=stack[-1];close=dict(zip('([{',')]}'))[opening]
        fail(field,text,pos,f'Brakuje {close} dla nawiasu na pozycji {pos+1}.',f'Dodaj {close} w odpowiednim miejscu po zawartości nawiasu.')
    for m in re.finditer(r'([A-Za-z]+)\s*\(\s*\)',text):
        fail(field,text,m.start(),f'Funkcja {m[1]} nie ma argumentu.',f'Podaj argument, np. {m[1]}(x).',m.end())
    equals=[i for i,c in enumerate(text) if c=='=']
    if equals and (not equation or len(equals)!=1):fail(field,text,equals[0],'Nieoczekiwany znak równości.','Podaj funkcję bez =.' if not equation else 'Podaj jedno równanie z jednym znakiem =.')
    sections=[(0,text)] if not equals else [(0,text[:equals[0]]),(equals[0]+1,text[equals[0]+1:])]
    for offset,part in sections:
        if not part.strip():fail(field,text,offset,'Brakuje strony równania.','Wpisz wyrażenie po obu stronach =.')
        normalized='';positions=[]
        for i,c in enumerate(part):
            replacement={'²':'**2','³':'**3','^':'**','−':'-','×':'*','÷':'/','π':'pi'}.get(c,c)
            normalized+=replacement;positions.extend([offset+i]*len(replacement))
        leading=len(normalized)-len(normalized.lstrip());normalized=normalized.strip();positions=positions[leading:leading+len(normalized)]
        from math_notation import implicit
        normalized,positions=implicit(normalized,positions)
        try:tree=ast.parse(normalized,mode='eval')
        except SyntaxError as error:
            local=max(0,(error.offset or 1)-1)
            # AST columns are per line; translate into the original input including Unicode expansions.
            local+=sum(len(v) for v in normalized.splitlines(keepends=True)[:(error.lineno or 1)-1])
            pos=positions[min(local,len(positions)-1)]
            fail(field,text,pos,'Nieprawidłowy zapis wyrażenia.', 'Sprawdź operator w zaznaczonym miejscu; między składnikami wpisz np. * lub +.')
        for n in ast.walk(tree):
            if isinstance(n,(ast.Attribute,ast.Subscript,ast.List,ast.Dict,ast.Lambda,ast.Compare,ast.BoolOp)):
                pos=positions[min(getattr(n,'col_offset',0),len(positions)-1)]
                fail(field,text,pos,'Ten zapis nie jest obsługiwanym wyrażeniem matematycznym.','Użyj liczb, zmiennych, działań i funkcji, np. sin(x).')
            if isinstance(n,ast.Call):
                if not isinstance(n.func,ast.Name) or n.func.id not in ('sin','cos','tan','exp','log','sqrt','Abs'):
                    fail(field,text,positions[min(n.col_offset,len(positions)-1)],'Nieznana funkcja.','Dostępne: sin, cos, tan, exp, log, sqrt, Abs.')
                if len(n.args)!=1 or n.keywords:fail(field,text,positions[min(n.col_offset,len(positions)-1)],'Nieprawidłowe argumenty funkcji.','Podaj dokładnie jeden argument, np. sin(x).')
    return None

def matrix_input(raw,field):
    text=raw if isinstance(raw,str) else json.dumps(raw,ensure_ascii=False)
    try:data=json.loads(text)
    except json.JSONDecodeError as e:fail(field,text,e.pos,'Błędny zapis macierzy JSON.','Zapisz wiersze w nawiasach i oddziel liczby przecinkami, np. [[1,2],[3,4]].')
    if not isinstance(data,list) or not data or not isinstance(data[0],list) or not data[0]:fail(field,text,0,'Brakuje wierszy macierzy.','Podaj np. [[1,2],[3,4]].')
    width=len(data[0]);row_matches=list(re.finditer(r'\[[^\[\]]*\]',text))
    if len(data)>6 or width>6:fail(field,text,0,'Macierz przekracza 6 × 6.','Zmniejsz liczbę wierszy lub kolumn.')
    for i,row in enumerate(data):
        start=row_matches[i].start() if i<len(row_matches) else 0
        end=row_matches[i].end() if i<len(row_matches) else len(text)
        if not isinstance(row,list) or len(row)!=width:fail(field,text,start,f'Wiersz {i+1} ma {len(row) if isinstance(row,list) else 0} elementów; wymagane {width}.','Uzupełnij lub usuń elementy, aby wszystkie wiersze miały tę samą długość.',end)
        for j,value in enumerate(row):
            if type(value) not in (str,int,float) or not re.fullmatch(r'-?\d{1,9}(?:[.,]\d{1,6}|/\d{1,9})?',str(value)):
                fail(field,text,start,f'Wiersz {i+1}, kolumna {j+1}: nieprawidłowy element.','Podaj liczbę lub ułamek w cudzysłowie, np. "2/3".',end)
            if '/' in str(value) and int(str(value).split('/')[1])==0:fail(field,text,start,f'Wiersz {i+1}, kolumna {j+1}: zerowy mianownik.','Podaj ułamek z mianownikiem różnym od zera.',end)
    return data,text,row_matches

def validate(data):
    if not isinstance(data,dict):raise ValueError('Wymagany obiekt JSON.')
    kind=data.get('task')
    if kind in ('integral','workspace'):math_input(data.get('expression',''),equation=kind=='workspace')
    if kind=='matrix':
        a,ta,_=matrix_input(data.get('a'),'a');op=data.get('operation')
        if op in ('det','inverse') and len(a)!=len(a[0]):fail('a',ta,0,'Ta operacja wymaga macierzy kwadratowej.','Liczba wierszy musi być równa liczbie kolumn.',len(ta))
        if op in ('multiply','add','solve'):
            b,tb,_=matrix_input(data.get('b'),'b')
            message=None
            if op=='multiply' and len(a[0])!=len(b):message=f'A ma {len(a[0])} kolumn, a B ma {len(b)} wierszy.'
            if op=='add' and (len(a)!=len(b) or len(a[0])!=len(b[0])):message='Macierze mają różne rozmiary.'
            if op=='solve' and (len(b)!=len(a) or len(b[0])!=1):message='B musi być jedną kolumną o liczbie wierszy jak A.'
            if message:fail('b',tb,0,message,'Dostosuj rozmiar macierzy B do wybranej operacji.',len(tb))
    return {'valid':True}
