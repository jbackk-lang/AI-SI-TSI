"""Compose independently read relations between two numbers. Exact bounded solver."""
import re,unicodedata
import sympy as s

NUM=r'-?\d{1,9}(?:[.,]\d{1,6})?(?:/\d{1,9}(?:[.,]\d{1,6})?)?'
KINDS={'suma':'sum','sume':'sum','roznica':'difference','roznice':'difference','iloczyn':'product','iloraz':'ratio'}
LABELS={'sum':'suma','difference':'różnica','product':'iloczyn','ratio':'iloraz','scale':'wielokrotność'}
ADJ={'dodatnie':'positive','dodatnich':'positive','nieujemne':'nonnegative','nieujemnych':'nonnegative','ujemne':'negative','ujemnych':'negative',
     'rzeczywiste':'real','rzeczywistych':'real','calkowite':'integer','calkowitych':'integer','kolejne':'consecutive','kolejnych':'consecutive'}
def plain(text):
    text=unicodedata.normalize('NFKD',text.lower().replace('ł','l').replace('−','-'))
    text=''.join(c for c in text if not unicodedata.combining(c))
    text=re.sub(r'(?<!\d)[.,;:!?]|[.,](?!\d)',' ',text)
    return ' '.join(text.split())
def value(text):
    parts=text.replace(',','.').split('/');v=s.Rational(parts[0])
    if len(parts)==2:
        denominator=s.Rational(parts[1])
        if denominator==0:raise ValueError('Wartość relacji ma zerowy mianownik.')
        v/=denominator
    return v

def formulate(text):
    if not isinstance(text,str) or not 1<=len(text.strip())<=1000:return None
    t=plain(text);tokens=t.split();flags=set();relations=[];position=0
    def actors(start,genitive=False):
        i=start;number='dwoch' if genitive else 'dwie';noun='liczb' if genitive else 'liczby';local=[]
        if i>=len(tokens) or tokens[i]!=number:return None
        i+=1
        while i<len(tokens) and tokens[i] in ADJ:local.append(ADJ[tokens[i]]);i+=1
        if i>=len(tokens) or tokens[i]!=noun:return None
        i+=1
        while i<len(tokens) and tokens[i] in ADJ:local.append(ADJ[tokens[i]]);i+=1
        flags.update(local);return i
    start=actors(0)
    if start is not None:
        position=start
        if position<len(tokens) and tokens[position]=='maja':position+=1
    elif tokens and tokens[0] in KINDS and actors(1,True) is not None:
        position=0
    else:return None
    x,y=s.symbols('x y',real=True)
    base={'schema':'tsi.text_model/1','family':'number_relations','method':'compositional_number_relations',
          'learned_language_model':False,'input':text,'unit':'number','variables':{'x':'pierwsza liczba','y':'druga liczba'}}
    def relation(kind,v,origin=None):
        if len(relations)>=6:raise ValueError('Podaj najwyżej sześć relacji dla dwóch liczb.')
        expr={'sum':x+y,'difference':x-y,'product':x*y,'ratio':x/y,'scale':x}[kind]
        rhs=v*y if kind=='scale' else v
        relations.append({'kind':kind,'label':LABELS[kind],'value':v,'lhs':expr,'rhs':rhs,'origin':origin})
    def frame():
        return [{'kind':r['kind'],'label':r['label'],'value':str(r['value']),'equation':str(r['lhs'])+' = '+str(r['rhs'])} for r in relations]
    def stop(message,status='needs_clarification'):
        return base|{'status':status,'reason':message,'equations':[],'recognized_equations':[r['equation'] for r in frame()],'relation_matrix':frame()}
    try:
        while position<len(tokens):
            if tokens[position] in ('i','a','oraz'):position+=1
            if position>=len(tokens):return stop('Brakuje relacji po spójniku. Podaj jej nazwę i wartość.')
            tail=' '.join(tokens[position:])
            if re.fullmatch(r'(?:(?:oblicz|wyznacz|znajdz)(?: te| obie)? liczby|jakie to liczby|zapisz (?:wzor|rownania|uklad rownan|rownanie kwadratowe)|uloz (?:wzor|rownania))',tail):position=len(tokens);break
            if tokens[position]=='ich':position+=1
            if position>=len(tokens):return stop('Brakuje nazwy relacji: suma, różnica, iloczyn albo iloraz.')
            # Ordered comparison clauses are independent of the first relation.
            tail=' '.join(tokens[position:]);comparison=re.match(rf'pierwsza jest o (?P<v>{NUM}) (?P<dir>wieksza|mniejsza) od drugiej(?: |$)',tail)
            if comparison:
                v=value(comparison['v'])
                if v<0:return stop('W wyrażeniu „większa/mniejsza o” podaj nieujemną różnicę.','inconsistent')
                relation('difference',v if comparison['dir']=='wieksza' else -v,'ordered_comparison');position+=len(comparison[0].split());continue
            comparison=re.match(rf'pierwsza jest (?P<v>{NUM}|dwa|trzy|cztery|piec) razy tak duza jak druga(?: |$)',tail)
            if comparison:
                words={'dwa':2,'trzy':3,'cztery':4,'piec':5};v=value(str(words.get(comparison['v'],comparison['v'])))
                relation('scale',v,'ordered_multiple');position+=len(comparison[0].split());continue
            op=tokens[position]
            if op not in KINDS:return stop('Nie przypisano fragmentu „'+' '.join(tokens[position:])+'”. Potrzebna jest nazwa relacji i jej wartość.')
            kind=KINDS[op];position+=1
            nested=actors(position,True)
            if nested is not None:position=nested
            if position<len(tokens) and tokens[position]=='ich':position+=1
            if position<len(tokens) and tokens[position] in ('wynosi','wynosza','rowna','rowny','to','='):position+=1
            elif position<len(tokens) and tokens[position]=='jest':
                position+=1
                if position<len(tokens) and tokens[position] in ('rowna','rowny'):position+=1
            if position>=len(tokens) or not re.fullmatch(NUM,tokens[position]):return stop('Podaj wartość relacji „'+LABELS[kind]+'”.')
            relation(kind,value(tokens[position]));position+=1
    except ValueError as error:return stop(str(error))
    if not relations:return stop('Podaj relacje między dwiema liczbami.')
    if 'positive' in flags and 'negative' in flags or 'nonnegative' in flags and 'negative' in flags:return stop('Dodatnie/nieujemne i ujemne liczby nie mogą spełniać tych samych warunków.','inconsistent')
    assumptions=[]
    if 'consecutive' in flags:
        relations.append({'kind':'difference','label':'kolejność liczb','value':s.Integer(1),'lhs':x-y,'rhs':s.Integer(1),'origin':'consecutive'})
        base['variables']={'x':'większa liczba','y':'mniejsza liczba'}
        assumptions.append('Dla kolejnych liczb przyjęto x = y + 1.')
    if any(r['kind']=='difference' and r.get('origin')!='consecutive' for r in relations):assumptions.append('Różnica oznacza x − y; kolejność jest pokazana w równaniu.')
    if any(r['kind']=='ratio' for r in relations):assumptions.append('Iloraz oznacza x / y, przy y ≠ 0.')
    constraints=[]
    for r in relations:
        polynomial=r['lhs']-r['rhs']
        if r['kind']=='ratio':polynomial=x-r['value']*y
        constraints.append(s.expand(polynomial))
    # Pick a linear relation, eliminate one variable, then intersect all remaining constraints.
    linear=next((p for p in constraints if s.Poly(p,x,y).total_degree()==1),None)
    if linear is None:return stop('Same iloczyny nie wyznaczają obu liczb. Podaj sumę, różnicę albo iloraz.')
    eliminated=x if s.diff(linear,x)!=0 else y;variable=y if eliminated==x else x
    substitution={eliminated:s.solve(linear,eliminated)[0]};polys=[]
    for constraint in constraints:
        p=s.Poly(s.expand(constraint.subs(substitution)),variable)
        if p.is_zero:continue
        if p.degree()==0:return stop('Rozpoznane relacje są ze sobą sprzeczne.','inconsistent')
        polys.append(p)
    if not polys:return stop('Relacje są zależne i nie wyznaczają obu liczb. Podaj jeszcze jedną niezależną relację.')
    poly=polys[0]
    for p in polys[1:]:poly=s.gcd(poly,p)
    if poly.degree()==0:return stop('Nie ma wspólnego rozwiązania podanych relacji.','inconsistent')
    expression=s.expand(poly.monic().as_expr());plain_variable=s.Symbol(str(variable));roots=s.solve(expression.xreplace({variable:plain_variable}),plain_variable)
    solutions=[];checks=[];rejected=[]
    for root in roots:
        pair={variable:root,eliminated:s.simplify(substitution[eliminated].subs(variable,root))};valid=all(v.is_real is True for v in pair.values());reason='Wymagane są liczby rzeczywiste.'
        if valid and any(r['kind']=='ratio' for r in relations) and pair[y]==0:valid=False;reason='Mianownik ilorazu y nie może być zerem.'
        if valid and 'integer' in flags and not all(v.is_integer is True for v in pair.values()):valid=False;reason='Wymagane są liczby całkowite.'
        if valid and 'positive' in flags and not all(v>0 for v in pair.values()):valid=False;reason='Wymagane są liczby dodatnie.'
        if valid and 'nonnegative' in flags and not all(v>=0 for v in pair.values()):valid=False;reason='Wymagane są liczby nieujemne.'
        if valid and 'negative' in flags and not all(v<0 for v in pair.values()):valid=False;reason='Wymagane są liczby ujemne.'
        residuals=[s.simplify((r['lhs']-r['rhs']).subs(pair)) for r in relations] if valid else []
        encoded={str(k):str(v) for k,v in sorted(pair.items(),key=lambda item:str(item[0]))}
        if valid and all(v==0 for v in residuals):solutions.append(encoded);checks.append({'residuals':[str(v) for v in residuals],'domain_valid':True})
        else:rejected.append({'solution':encoded,'reason':reason})
    domains=[label for key,label in [('integer','liczby całkowite'),('positive','dodatnie'),('nonnegative','nieujemne'),('negative','ujemne')] if key in flags]
    result=base|{'status':'modeled' if solutions else 'inconsistent','domain':'real','domain_label':', '.join(domains) if domains else 'liczby rzeczywiste',
         'equations':[r['equation'] for r in frame()],'relation_matrix':frame(),'givens':{str(i+1):str(r['value']) for i,r in enumerate(relations)},
         'reduced_expression':str(expression),'solve_variable':str(variable),'algebraic_roots':[str(r) for r in roots],
         'solutions':solutions,'substitution_checks':checks,'rejected_solutions':rejected,'assumptions':assumptions,
         'explanation':['Osobno rozpoznano relacje i wartości.','Zbudowano układ oraz sprawdzono wszystkie jego relacje i dziedzinę.']}
    if not solutions:result['reason']='Żadne rozwiązanie nie spełnia wszystkich rozpoznanych relacji i warunków dziedziny.'
    if poly.degree()==2:
        a,b,c=s.Poly(expression,variable).all_coeffs();result['quadratic']={'a':str(a),'b':str(b),'c':str(c),'discriminant':str(s.discriminant(expression,variable)),'real_roots':sum(r.is_real is True for r in roots)}
    return result
