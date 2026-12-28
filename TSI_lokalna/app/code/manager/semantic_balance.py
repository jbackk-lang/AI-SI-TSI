"""Typed linear relations shared by bounded percentage and balance readings.

Readers must consume their entire input. No exam answers or fitted constants.
"""
import re
import sympy as s
from physical_units import plain

NUM=r'(?:\d{1,3}(?: \d{3})+|\d{1,9})(?:[.,]\d{1,6})?'
def number(text):return s.Rational(text.replace(' ','').replace(',','.'))
def normalized(text):return ' '.join(plain(text).replace('−','-').split()).strip()

def solve(text,variables,relations,targets,unit,positive=(),bounds=()):
    from semantic_graph import Graph
    graph=Graph(text,'percentage_and_balance',unit)
    for key,label in variables.items():graph.quantity(key,label,'positive' if key in positive else 'real')
    for label,eq in relations:graph.equation(label,eq)
    for predicate in bounds:graph.condition('Zakres wielkości fizycznej lub przyznanej kwoty',predicate)
    graph.targets=list(targets)
    graph.evidence=[{'label':'Cały opis dopasowany przez czytnik relacji procentowych i bilansu','start':0,'end':len(text),'text':text}]
    result=graph.solve()
    result['residuals']=result.get('proof_checks',[{}])[0].get('residuals',[]) if result.get('proof_checks') else []
    return result

def percent(text,t):
    m=re.fullmatch(rf'(?:wiadomo,? ze )?(?P<p>{NUM})\s*% (?:pewnej|szukanej|tej) (?P<positive>dodatniej )?liczby jest o (?P<delta>{NUM}) (?P<direction>mniejsze|wieksze) od (?P<q>{NUM})\s*% tej (?:samej )?liczby[.]? (?:wyznacz|oblicz|znajdz) (?:te|ta|szukana) liczbe[.]?',t)
    if not m:return None
    x=s.Symbol('x',real=True);p,q,delta=map(number,(m['p'],m['q'],m['delta']))
    sign=-1 if m['direction']=='mniejsze' else 1
    return solve(text,{'x':'szukana liczba'},[('Porównanie części procentowych',p*x/100-q*x/100-sign*delta)],['x'],'number',positive=['x'] if m['positive'] else [])

def container(text,t):
    m=re.fullmatch(rf'(?:do|ze) (?P<object>zbiornika|naczynia|baku) wypelnionego w (?P<before>{NUM})\s*% woda (?P<verb>dolano|odlano) (?P<change>{NUM}) (?P<unit>litrow|litry|l|mililitrow|ml) wody[.] teraz woda wypelnia (?P<after>{NUM})\s*% pojemnosci (?P=object)[.] (?P<goal>ile (?:litrow|mililitrow) wody jest teraz w (?:zbiorniku|naczyniu|baku)|jaka jest pojemnosc (?:zbiornika|naczynia|baku)|ile (?:litrow|mililitrow) wody bylo poczatkowo w (?:zbiorniku|naczyniu|baku))[?](?: wybierz wlasciwa odpowiedz sposrod podanych[.] (?P<options>.+))?',t)
    if not m:return None
    location={'zbiornika':'zbiorniku','naczynia':'naczyniu','baku':'baku'}[m['object']]
    if m['goal'].startswith('jaka'):
        if not m['goal'].endswith(m['object']):return None
    elif not m['goal'].endswith(location):return None
    options=m['options']
    if options and not re.fullmatch(rf'a[.] {NUM} (?:litry|litrow|mililitrow|l|ml) b[.] {NUM} (?:litry|litrow|mililitrow|l|ml) c[.] {NUM} (?:litry|litrow|mililitrow|l|ml) d[.] {NUM} (?:litry|litrow|mililitrow|l|ml)[.]?',options):return None
    before,after,change=map(number,(m['before'],m['after'],m['change']))
    # A single physical substance, fixed capacity; balance tracks the transferred volume.
    if not 0<=before<=100 or not 0<=after<=100:return {'input':text,'status':'inconsistent','reason':'Wypełnienie zbiornika musi mieścić się w zakresie 0–100%.','method':'typed_relations_and_exact_linear_system'}
    cap,initial,now=s.symbols('capacity initial now',real=True)
    sign=1 if m['verb']=='dolano' else -1
    target='capacity' if m['goal'].startswith('jaka') else 'initial' if 'poczatkowo' in m['goal'] else 'now'
    unit='ml' if m['unit'] in ('mililitrow','ml') else 'l'
    requested='ml' if 'mililitrow' in m['goal'] else 'l' if 'litrow' in m['goal'] else unit
    if requested!=unit:
        # Keep one canonical unit for equations and all outputs.
        factor=1000 if unit=='l' else s.Rational(1,1000)
        change*=factor;unit=requested
    result=solve(text,{'capacity':'pojemność zbiornika','initial':'początkowa objętość wody','now':'końcowa objętość wody'},
      [('Początkowy stopień wypełnienia',initial-before*cap/100),('Końcowy stopień wypełnienia',now-after*cap/100),('Bilans objętości',now-initial-sign*change)],
      [target],unit,positive=['capacity'],bounds=[initial>=0,initial<=cap,now>=0,now<=cap])
    if options and result.get('verified'):
        expected=s.Rational(result['solutions'][0][target])*(s.Rational(1,1000) if unit=='ml' else 1)
        choices=[]
        for choice in re.finditer(rf'(?P<label>[abcd])[.] (?P<value>{NUM}) (?P<unit>litry|litrow|mililitrow|l|ml)',options):
            amount=number(choice['value'])*(s.Rational(1,1000) if choice['unit'] in ('ml','mililitrow') else 1)
            if amount==expected:choices.append(choice['label'].upper())
        result['matching_options']=choices
        if len(choices)==1:result['reason']+=' Poprawna odpowiedź: '+choices[0]+'.'
        else:result.update(status='needs_clarification',verified=False,reason='Warianty odpowiedzi nie zawierają dokładnie jednego poprawnego wyniku; sprawdź podane możliwości.')
    return result

def allocation(text,t):
    # Declaration, total expenditure, two individual rates, then the requested allocation.
    declaration=rf'(?:zarzad (?:firmy|przedsiebiorstwa) wydzielil z budzetu kwote|przyznano) (?P<total>{NUM}) (?:zlotych|zl) lacznie na projekty badawcze dla dwoch zespolow: a i b[.] '
    expenditure=rf'(?:w pierwszym polroczu realizacji tych projektow )?oba zespoly wykorzystaly lacznie (?P<spent>{NUM}) (?:zlotych|zl) [–-] '
    rates=rf'zespol (?P<first>a|b) wykorzystal (?P<p>{NUM})\s*% przyznanych mu srodkow,? a zespol (?P<second>a|b) wykorzystal (?P<q>{NUM})\s*% przyznanych mu srodkow[.] '
    goal=r'oblicz kwote przyznana zespolowi (?P<target>a|b)(?: na realizacje projektu badawczego)?[.](?: zapisz obliczenia[.])?'
    m=re.fullmatch(declaration+expenditure+rates+goal,t)
    if not m:return None
    if m['first']==m['second']:return {'input':text,'status':'needs_clarification','reason':'Podano dwa procenty dla tego samego zespołu; brakuje udziału drugiego zespołu.','method':'typed_relations_and_exact_linear_system'}
    total,spent,p,q=map(number,(m['total'],m['spent'],m['p'],m['q']))
    a,b=s.symbols('a b',real=True);names={'a':a,'b':b}
    if not 0<=p<=100 or not 0<=q<=100:return {'input':text,'status':'inconsistent','reason':'Udział wykorzystanych środków musi mieścić się w zakresie 0–100%.','method':'typed_relations_and_exact_linear_system'}
    return solve(text,{'a':'środki przyznane zespołowi A','b':'środki przyznane zespołowi B'},
      [('Suma przyznanych środków',a+b-total),('Suma wykorzystanych części',p*names[m['first']]/100+q*names[m['second']]/100-spent)],
      [m['target']],'zł',bounds=[a>=0,b>=0])

def run(text):
    if not isinstance(text,str) or not 1<=len(text)<=1000:return None
    t=normalized(text)
    for reader in (percent,container,allocation):
        result=reader(text,t)
        if result is not None:return result
    return None
