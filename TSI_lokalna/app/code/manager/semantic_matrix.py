"""Bounded semantic dependency matrix. Exact tool, not a learned arithmetic engine."""
import ast
import json
import re
from fractions import Fraction
from pathlib import Path

class MatrixError(ValueError):
    def __init__(self,message,position=None,node=None):
        super().__init__(message);self.position=position;self.node=node

OPS={'add':('+',2),'sub':('−',2),'mul':('×',2),'div':('÷',2),'pow':('^',2),'neg':('−',1),'pos':('+',1)}
ASTOPS={ast.Add:'add',ast.Sub:'sub',ast.Mult:'mul',ast.Div:'div',ast.Pow:'pow',ast.USub:'neg',ast.UAdd:'pos'}
WORDS={}
for op,forms in {
 'add':'suma sumę sumy', 'sub':'różnica różnicę różnicy',
 'mul':'iloczyn iloczynu pomnóż', 'div':'iloraz ilorazu podziel',
 'pow':'potęga potęgę potęgi', 'neg':'minus'}.items():
    for form in forms.split():WORDS[form]=op

def scalar(value):
    text=str(value).strip()
    if not re.fullmatch(r'[+-]?\d{1,12}(?:\.\d{1,6})?(?:/[1-9]\d{0,11})?',text):
        raise MatrixError('Wartość musi być liczbą, np. 3, -2.5 lub 3/4.')
    a,*b=text.split('/');return Fraction(a)/(int(b[0]) if b else 1)

def normalize(text):
    if not isinstance(text,str) or not text.strip():raise MatrixError('Wpisz wyrażenie lub opis.')
    if len(text)>512:raise MatrixError('Skróć zapis do 512 znaków.')
    out='';positions=[]
    for i,c in enumerate(text):
        token={'^':'**','²':'**2','³':'**3','−':'-','×':'*','÷':'/'}.get(c,c)
        out+=token;positions.extend([i]*len(token))
    return out,positions

def expression_matrix(text):
    normalized,positions=normalize(text)
    leading=len(normalized)-len(normalized.lstrip());normalized=normalized.strip();positions=positions[leading:leading+len(normalized)]
    try:tree=ast.parse(normalized,mode='eval')
    except (SyntaxError,RecursionError) as e:
        col=max(0,(getattr(e,'offset',1) or 1)-1)
        raise MatrixError('Błędny zapis: sprawdź nawiasy, operator i brakujący argument.',positions[min(col,len(positions)-1)])
    if len(list(ast.walk(tree)))>100:raise MatrixError('Za dużo elementów; uprość wyrażenie.')
    rows=[]
    def visit(n):
        # Source segments preserve decimals exactly, without conversion through floats.
        if isinstance(n,ast.Constant) and type(n.value) in (int,float):
            raw=ast.get_source_segment(normalized,n);scalar(raw);row={'kind':'number','value':raw}
        elif isinstance(n,ast.Name) and re.fullmatch('[a-zA-Z][a-zA-Z0-9_]{0,23}',n.id):row={'kind':'variable','name':n.id}
        elif isinstance(n,(ast.BinOp,ast.UnaryOp)) and type(n.op) in ASTOPS:
            children=[n.left,n.right] if isinstance(n,ast.BinOp) else [n.operand]
            row={'kind':'operation','op':ASTOPS[type(n.op)],'args':[visit(c) for c in children]}
        else:raise MatrixError('Obsługiwane są liczby, zmienne, nawiasy i działania + − × ÷ ^.')
        row['id']='n'+str(len(rows)+1);row['source']=ast.get_source_segment(normalized,n);rows.append(row);return row['id']
    root=visit(tree.body)
    return {'rows':rows,'root':root,'source':text,'reader':'symbolic_syntax'}

def description_matrix(text):
    """Recursive prefix grammar; every word must be consumed, no ignored suffixes."""
    normalize(text)
    tokens=[(m.group(),m.start()) for m in re.finditer(r'\d+(?:[.,]\d+)?|[A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźż_]+|[^\s]',text)]
    cursor=0;rows=[]
    def read(role='wynik'):
        nonlocal cursor
        if cursor>=len(tokens):raise MatrixError('Brakuje argumentu: '+role+'.',len(text))
        word,pos=tokens[cursor];cursor+=1;key=word.casefold()
        if re.fullmatch(r'\d+(?:[.,]\d+)?',word):row={'kind':'number','value':word.replace(',','.')}
        elif key in WORDS:
            op=WORDS[key]
            if cursor<len(tokens) and tokens[cursor][0].casefold() in ('liczb','liczby'):cursor+=1
            left=read('licznik / dzielna' if op=='div' else 'pierwszy argument')
            args=[left]
            if op!='neg':
                if cursor>=len(tokens) or tokens[cursor][0].casefold() not in ('i','oraz','przez','do'):
                    raise MatrixError('Oddziel argumenty słowem „i”, „oraz” lub „przez”.',tokens[cursor][1] if cursor<len(tokens) else len(text))
                separator=tokens[cursor][0].casefold();cursor+=1
                if separator=='przez' and op not in ('div','mul'):raise MatrixError('„Przez” pasuje do mnożenia lub dzielenia.',pos)
                if separator=='do' and op!='pow':raise MatrixError('„Do” służy tu do wskazania wykładnika potęgi.',pos)
                args.append(read('mianownik / dzielnik' if op=='div' else 'drugi argument'))
            row={'kind':'operation','op':op,'args':args}
        elif re.fullmatch('[a-zA-Z]',word):row={'kind':'variable','name':word}
        else:raise MatrixError('Nie rozpoznano słowa „'+word+'”. Użyj nazwy działania lub liczby.',pos)
        row['id']='n'+str(len(rows)+1);rows.append(row);return row['id']
    root=read()
    if cursor<len(tokens) and tokens[cursor][0]=='.':cursor+=1
    if cursor!=len(tokens):raise MatrixError('Niewykorzystany fragment od „'+tokens[cursor][0]+'”. Doprecyzuj działanie.',tokens[cursor][1])
    return {'rows':rows,'root':root,'source':text,'reader':'controlled_compositional_grammar'}

def role_clause_guard(clauses):
    import unicodedata
    for clause in clauses:
        folded=unicodedata.normalize('NFKD',clause.lower().replace('ł','l'))
        folded=''.join(c for c in folded if not unicodedata.combining(c))
        positions=[bool(re.search(pattern,folded)) for pattern in (r'\bnaprzeciw\b',r'\bprzy\s+kacie\b',r'\bprzeciwprostokatna\b')]
        roles=[bool(re.search(pattern,folded)) for pattern in (r'\blicznik\w*\b|\bgor(?:y|ze|e|nej)\b',r'\bmianownik\w*\b|\bd(?:ole|olu|ol|olnej)\b')]
        if sum(positions)!=1:raise MatrixError('W jednym fragmencie musi być jeden rodzaj boku: naprzeciw kąta, przy kącie albo przeciwprostokątna. Sprzeczne role wymagają doprecyzowania.')
        if sum(roles)!=1:raise MatrixError('Przypisz fragment do jednej roli: licznika albo mianownika.')

def learned_ratio_matrix(text):
    """Learned slot predictions checked against a complete controlled reading."""
    import hashlib
    import torch
    from torch import nn
    from foundation_reader import features
    from ratio_semantics import parse_ratio
    try:parts=parse_ratio(text)
    except ValueError as error:raise MatrixError(str(error))
    artifact=Path(__file__).parent/'role_matrix_artifacts'
    report=json.loads((artifact/'report.json').read_text(encoding='utf-8-sig'))
    checkpoint=artifact/'candidate.pt'
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest()!=report['sha256']:raise MatrixError('Niezgodna suma wag czytnika ról.')
    model=nn.Sequential(nn.Linear(1024,96),nn.Tanh(),nn.Linear(96,6))
    model.load_state_dict(torch.load(checkpoint,map_location='cpu',weights_only=True));model.eval()
    with torch.no_grad():probabilities=model(torch.stack([features(p['canonical']) for p in parts])).softmax(-1)
    slots={};evidence=[];names=['naprzeciw','przy','przeciwprostokatna']
    for part,p in zip(parts,probabilities):
        confidence,index=p.max(0);role,side=divmod(int(index),3)
        if float(confidence)<.9 or (role,side)!=(part['role'],part['side']):
            raise MatrixError('Czytnik i kontrola znaczenia nie potwierdzają tej samej roli. Doprecyzuj fragment „'+part['text']+'”.')
        slots[role]=side;evidence.append({'text':part['text'],'canonical':part['canonical'],'role':'licznik' if role==0 else 'mianownik','side':names[side],'confidence':float(confidence),'semantic_check':True})
    mapping={(0,2):'sin',(1,2):'cos',(0,1):'tan',(1,0):'cot'}
    return {'root':'ratio','rows':[{'id':'numerator','kind':'variable','name':names[slots[0]]},
        {'id':'denominator','kind':'variable','name':names[slots[1]]},
        {'id':'ratio','kind':'operation','op':'div','args':['numerator','denominator']}],
        'reader':'learned_roles_with_semantic_check','verified_roles':True,'evidence':evidence,'function':mapping.get((slots[0],slots[1]))}

def evaluate(matrix,bindings=None):
    if not isinstance(matrix,dict):raise MatrixError('Macierz musi zawierać wiersze i identyfikator wyniku.')
    rows=matrix.get('rows');root=matrix.get('root')
    if not isinstance(rows,list) or not 1<=len(rows)<=64:raise MatrixError('Macierz wymaga od 1 do 64 wierszy.')
    index={}
    for row in rows:
        if not isinstance(row,dict) or not isinstance(row.get('id'),str) or not re.fullmatch(r'[a-zA-Z0-9_]{1,24}',row['id']):raise MatrixError('Każdy wiersz wymaga krótkiego identyfikatora.')
        if row['id'] in index:raise MatrixError('Powtórzony identyfikator '+row['id']+'.',node=row['id'])
        index[row['id']]=row
    if not isinstance(root,str) or root not in index:raise MatrixError('Brakuje wiersza wyniku.')
    if bindings is None:bindings={}
    if not isinstance(bindings,dict):raise MatrixError('Wartości zmiennych podaj jako obiekt nazw i liczb.')
    values={};forms={};active=set();order=[];missing=[]
    def visit(key):
        if not isinstance(key,str) or key not in index:raise MatrixError('Brakuje wiersza argumentu: '+str(key)+'.')
        if key in active:raise MatrixError('Cykl zależności w wierszu '+key+'.',node=key)
        if key in values:return values[key]
        active.add(key);row=index[key];kind=row.get('kind')
        if kind=='number':value=scalar(row.get('value'));form=str(value)
        elif kind=='variable':
            name=row.get('name')
            if not isinstance(name,str) or not re.fullmatch('[a-zA-Z][a-zA-Z0-9_]{0,23}',name):raise MatrixError('Nieprawidłowa nazwa zmiennej.',node=key)
            value=scalar(bindings[name]) if name in bindings else None;form=name
            if value is None:missing.append({'node':key,'name':name,'message':'Podaj wartość niewiadomej '+name+'.'})
        elif kind=='operation':
            op=row.get('op');args=row.get('args')
            if not isinstance(op,str) or op not in OPS or not isinstance(args,list) or len(args)!=OPS[op][1]:raise MatrixError('Nieprawidłowe działanie lub liczba argumentów.',node=key)
            v=[visit(arg) for arg in args];f=[forms[arg] for arg in args]
            form='('+f[0]+' '+OPS[op][0]+' '+f[1]+')' if len(f)==2 else '('+OPS[op][0]+f[0]+')'
            if op=='div' and v[1]==0:raise MatrixError('Mianownik / dzielnik wynosi zero.',node=key)
            if op=='pow' and v[1] is not None and (v[1].denominator!=1 or abs(v[1])>12):raise MatrixError('Wykładnik musi być całkowity od −12 do 12.',node=key)
            if op=='pow' and v[0]==0 and v[1] is not None and v[1]<=0:raise MatrixError('Zero do potęgi niedodatniej nie ma tu określonej wartości.',node=key)
            if any(x is None for x in v):value=None
            elif op=='add':value=v[0]+v[1]
            elif op=='sub':value=v[0]-v[1]
            elif op=='mul':value=v[0]*v[1]
            elif op=='div':value=v[0]/v[1]
            elif op=='pow':
                if max(v[0].numerator.bit_length(),v[0].denominator.bit_length())*abs(int(v[1]))>4096:raise MatrixError('Potęga przekracza zakres obliczeń.',node=key)
                value=v[0]**int(v[1])
            elif op=='neg':value=-v[0]
            else:value=v[0]
        else:raise MatrixError('Nieznany rodzaj wiersza.',node=key)
        if value is not None and max(value.numerator.bit_length(),value.denominator.bit_length())>4096:raise MatrixError('Wynik przekracza zakres obliczeń.',node=key)
        values[key]=value;forms[key]=form;active.remove(key);order.append(key);return value
    result=visit(root)
    if len(values)!=len(rows):raise MatrixError('Macierz zawiera wiersze niezwiązane z wynikiem.')
    rendered=[]
    for key in order:
        row=dict(index[key]);row['expression']=forms[key];row['result']=str(values[key]) if values[key] is not None else None
        if row.get('kind')=='operation':row['roles']=['licznik / dzielna','mianownik / dzielnik'] if row['op']=='div' else ['podstawa','wykładnik'] if row['op']=='pow' else ['argument'] if len(row['args'])==1 else ['pierwszy argument','drugi argument']
        rendered.append(row)
    return {'status':'needs_clarification' if missing else 'verified','root':root,'rows':rendered,'expression':forms[root],
            'result':str(result) if result is not None else None,'missing':missing,'evaluation_order':order,
            'method':'exact_dependency_matrix','neural_arithmetic':False,'reader':matrix.get('reader','explicit_matrix')}

def run(request):
    try:
        mode=request.get('mode','expression')
        if mode=='auto':return auto_matrix(request)
        if mode=='expression':matrix=expression_matrix(request.get('text',''))
        elif mode=='description':matrix=description_matrix(request.get('text',''))
        elif mode=='roles':matrix=learned_ratio_matrix(request.get('text',''))
        elif mode=='matrix':matrix=request.get('matrix')
        else:raise MatrixError('Wybierz zapis wzoru, opis kontrolowany lub macierz.')
        if mode=='roles':
            if request.get('bindings') is not None and not isinstance(request['bindings'],dict):raise MatrixError('Wartości boków podaj jako obiekt nazw i liczb.')
            for name,value in (request.get('bindings') or {}).items():
                if name in ('naprzeciw','przy','przeciwprostokatna') and scalar(value)<=0:raise MatrixError('Długość boku '+name+' musi być dodatnia.')
        result=evaluate(matrix,request.get('bindings'))
        if mode=='roles':
            result.update(experimental=False,verified_roles=matrix['verified_roles'],evidence=matrix['evidence'],function=matrix['function'],scope='Role potwierdzone przez sieć i pełny odczyt kontrolowany. Nowe nazwy mają jawne definicje; nie jest to ogólne rozumienie języka.')
            if not matrix.get('verified_roles') and request.get('confirm_roles') is not True:
                result.update(status='needs_confirmation',result=None,confirmation_required=True)
                for row in result['rows']:
                    if row.get('kind')=='operation':row['result']=None
        return result
    except MatrixError as e:return {'status':'needs_clarification','message':str(e),'position':e.position,'node':e.node}

def auto_matrix(request):
    """At most three fixed readers, no prompt mutation, no self-certified training.
    Alternatives construct fresh graphs, rather than looking up complete tasks.
    """
    text=request.get('text','');normalize(text)
    attempts=[];candidates=[]
    # Avoid silently interpreting ordinary words as variable names in auto mode.
    expression_eligible=bool(re.search(r'[0-9+*/^×÷()²³−-]',text)) or bool(re.fullmatch(r'\s*[a-zA-Z]\s*',text))
    role_eligible=bool(re.search(r'licznik|mianownik|góry|górze|górę|dole|dołu|dół|dzielimy|podziel',text,re.I))
    for mode in ('expression','description','roles'):
        if mode=='expression' and not expression_eligible or mode=='roles' and not role_eligible:
            attempts.append({'reader':mode,'status':'skipped','reason':'Brak oznak tego rodzaju zapisu.'});continue
        result=run(dict(request,mode=mode))
        attempts.append({'reader':mode,'status':result['status'],'reason':result.get('message','Zbudowano macierz; sprawdź role.' if result.get('experimental') else 'Zbudowano macierz zależności.')})
        if result.get('rows'):candidates.append(result)
    if not candidates:
        messages=[a['reason'] for a in attempts if a['status']!='skipped']
        return {'status':'needs_clarification','message':'Nie udało się jednoznacznie zbudować macierzy. '+(' '.join(messages)),
                'attempts':attempts,'automatic_matrix':True,'training_performed':False,'stop_reason':'no_valid_structure'}
    signatures={c['expression'] for c in candidates}
    if len(signatures)>1:
        return {'status':'needs_clarification','message':'Różne odczyty dają różne zależności. Wskaż zamierzone nawiasy lub role.',
                'alternatives':[{'expression':c['expression'],'reader':c['reader']} for c in candidates],
                'attempts':attempts,'automatic_matrix':True,'training_performed':False,'stop_reason':'conflicting_structures'}
    result=candidates[0]
    # Neural candidates remain proposals even at high model confidence.
    if result.get('experimental') and request.get('confirm_roles') is not True:
        result['status']='needs_confirmation';result['result']=None
        result['confirmation_required']=True
        # Intermediate arithmetic cannot appear certified before role confirmation.
        for row in result['rows']:
            if row.get('kind')=='operation':row['result']=None
    result.update(attempts=attempts,automatic_matrix=True,training_performed=False,
                  stop_reason='check_roles' if result.get('confirmation_required') else 'missing_values' if result.get('missing') else 'verified_structure')
    return result
