"""Teacher-only strong-Kleene lessons and scope-aware Polish language cases.

No part of this module is imported by answer_source or the runtime model.
Initial words are crossed with all three labels, not used as a classifier.
"""
import itertools,re
from logical_rehearsal_cases import gate,oracle_checks

LEGEND='T oznacza prawdę, F oznacza fałsz, U oznacza brak rozstrzygnięcia. Stosujemy silną logikę trójstanową Kleene’a.'
OPS=('BUF','NOT','AND','OR','NAND','NOR','XOR','XNOR','IMPLIES')
def row(identifier,context,question,answer,kind,**metadata):
    return dict(id=identifier,context=context,question=question,answer=answer,
                answer_span=None,missing=False,kind=kind,**metadata)

def build_logic():
    oracle_checks()
    out={split:[] for split in ('train','dev','held')}
    for op in OPS:
        arguments=[(a,None) for a in 'TFU'] if op in ('BUF','NOT') else list(itertools.product('TFU',repeat=2))
        for a,b in arguments:
            expression=f'{op} {a}' if b is None else f'{a} {op} {b}'
            expected=gate(op,a,b)
            for split,prompt in [('train',f'Wyznacz wartość wyrażenia {expression}. Podaj T, F lub U.'),('dev',f'Oblicz w logice trójstanowej: {expression}.')]:
                out[split].append(row(f'{split}-gate-{op}-{a}-{b}',LEGEND,prompt,expected,'gate'))
    # Every opening has examples for T, F and U; topic uncertainty cannot leak
    # into an unrelated proposition. Held topics do not appear in training.
    topics={
      'train':[('lampa świeci','lampa nie świeci'),('pada deszcz','nie pada deszcz')],
      'dev':[('drzwi są otwarte','drzwi nie są otwarte')],
      'held':[('silnik pracuje','silnik nie pracuje'),('okno jest zamknięte','okno nie jest zamknięte')]}
    prefixes=['Tak, zgadzam się w sprawie terminu.','Nie, termin spotkania jest inny.','Nie wiem, o której będzie spotkanie.']
    for split,pairs in topics.items():
        for index,(positive,negative) in enumerate(pairs):
            facts={'T':positive+'.','F':negative+'.','U':'Nie wiadomo, czy '+positive+'.'}
            variants=[(prefix+' '+facts[value],value,'opening-'+str(p)) for p,prefix in enumerate(prefixes) for value in 'TFU']
            variants += [
              ('Tak, '+negative+'.','F','yes-negation'),
              ('Nie, '+positive+'.','T','no-confirmation'),
              ('Nie wiem, czy '+positive+'.','U','uncertainty'),
              ('Nie jest prawdą, że '+negative+'.','T','double-negation'),
              ('To nieprawda, że '+positive+'.','F','negation-scope'),
              ('Nie wiem, jaki jest dzień, ale '+positive+'.','T','separate-uncertainty'),
              ('Nie wiem, jaki jest dzień, ale '+negative+'.','F','separate-uncertainty')]
            for n,(context,value,kind) in enumerate(variants):
                out[split].append(row(f'{split}-scope-{index}-{n}',context,
                  f'Oceń zdanie „{positive}”. Podaj T, F lub U.',value,kind))
    # Composition held aside: new parenthesized structures, not training cases.
    for a,b,c in itertools.product('TFU',repeat=3):
        formulas=[(f'NOT ({a} AND {b}) OR {c}',gate('OR',gate('NOT',gate('AND',a,b)),c)),
                  (f'({a} IMPLIES {b}) AND NOT {c}',gate('AND',gate('IMPLIES',a,b),gate('NOT',c)))]
        for i,(expression,value) in enumerate(formulas):
            out['held'].append(row(f'held-composed-{a}{b}{c}-{i}',LEGEND,
                  f'Jaki wynik daje {expression}? Podaj T, F lub U.',value,'composition'))
    for i,case in enumerate(inverse_cases()):
        expression=case['expression'];result=case['result'];answer=format_values(case['solutions'])
        out['train'].append(row(f'train-inverse-{i}',LEGEND,
           f'Wyznacz wszystkie wartości X spełniające {expression} = {result}. Zwróć zbiór T/F/U albo pusty zbiór {{}}.',answer,'inverse',solutions=case['solutions']))
        out['dev'].append(row(f'dev-inverse-{i}',LEGEND,
           f'Wynik operacji {expression} to {result}. Jakie wartości może mieć brakujący argument X? Wypisz wszystkie jako zbiór.',answer,'inverse',solutions=case['solutions']))
    for op,known,result in itertools.product(('AND','OR','XOR','IMPLIES'),'TFU','TFU'):
        solutions=[a for a in 'TFU' if gate('NOT',gate(op,a,known))==result]
        out['held'].append(row(f'held-inverse-{op}-{known}-{result}',LEGEND,
           f'Znajdź wszystkie X, dla których NOT (X {op} {known}) = {result}. Odpowiedz zbiorem.',format_values(solutions),'inverse',solutions=solutions))
    binary_legend='Stosujemy logikę dwustanową klasyczną: T oznacza prawdę, F oznacza fałsz. Dopuszczalne wartości argumentów to wyłącznie T i F. Brak wiedzy nie oznacza fałszu.'
    for op in OPS:
        arguments=[(a,None) for a in 'TF'] if op in ('BUF','NOT') else list(itertools.product('TF',repeat=2))
        for a,b in arguments:
            expression=f'{op} {a}' if b is None else f'{a} {op} {b}'
            for split in ('train','dev'):
                question=f'Logika dwustanowa: {expression}.' if split=='train' else f'Oblicz w logice klasycznej: {expression}.'
                out[split].append(row(f'{split}-binary-{op}-{a}-{b}',binary_legend,question,gate(op,a,b),'gate',logic_mode='binary'))
    for i,case in enumerate(inverse_cases('binary')):
        for split in ('train','dev'):
            question=(f'Wyznacz wszystkie X: {case["expression"]} = {case["result"]}. Zwróć zbiór.' if split=='train' else f'Jakie argumenty X mogą dać wynik {case["result"]} w działaniu {case["expression"]}? Podaj zbiór.')
            out[split].append(row(f'{split}-binary-inverse-{i}',binary_legend,question,format_values(case['solutions']),'inverse',solutions=case['solutions'],logic_mode='binary'))
    for split,expressions in [('train',('NOT U','T AND U','U OR F')),('dev',('BUF U','F IMPLIES U','U XOR T')),('held',('U AND F','NOT (T OR U)','U EQUIV U'))]:
        for i,expression in enumerate(expressions):
            out[split].append(row(f'{split}-binary-domain-{i}',binary_legend,
              f'Oblicz w logice dwustanowej: {expression}.','Doprecyzuj: U nie należy do logiki dwustanowej.','mode_error',logic_mode='binary'))
    keys=lambda rows:{(r['context'],r['question']) for r in rows}
    assert not(keys(out['train'])&keys(out['dev']))
    assert not(keys(out['train'])&keys(out['held']))
    for opening in ('Tak','Nie,','Nie wiem'):
        labels={r['answer'] for r in out['train'] if r['kind'].startswith('opening') and r['context'].startswith(opening)}
        assert labels==set('TFU'),(opening,labels)
    return out

def inverse_cases(mode='ternary'):
    assert mode in ('binary','ternary')
    states='TF' if mode=='binary' else 'TFU'
    cases=[]
    for op in OPS:
        for result in states:
            if op in ('BUF','NOT'):
                cases.append(dict(expression=f'{op} X',result=result,solutions=[a for a in states if gate(op,a)==result]))
            else:
                for known in states:
                    for side in (0,1):
                        expression=f'X {op} {known}' if side==0 else f'{known} {op} X'
                        solutions=[a for a in states if (gate(op,a,known) if side==0 else gate(op,known,a))==result]
                        cases.append(dict(expression=expression,result=result,solutions=solutions))
    assert len(cases)==(60 if mode=='binary' else 132)
    assert next(r['solutions'] for r in cases if r['expression']=='X AND F' and r['result']=='F')==list(states)
    assert next(r['solutions'] for r in cases if r['expression']=='X AND T' and r['result']=='F')==['F']
    assert next(r['solutions'] for r in cases if r['expression']=='X AND F' and r['result']=='T')==[]
    return cases

def format_values(values):return '{'+', '.join(values)+'}'

def correct_logic_row(row,text,termination):
    if row['kind']=='mode_error':return termination=='model_eos' and text.strip().casefold().rstrip('.')==row['answer'].casefold().rstrip('.')
    if row['kind']!='inverse':return correct_logic(text,row['answer'],termination)
    if termination!='model_eos':return False
    text=text.strip().upper().rstrip('.')
    if not row['solutions']:return text in ('{}','∅','BRAK ROZWIĄZANIA','BRAK ROZWIĄZAŃ')
    # Accept ordering and separators, but no unrecognised commentary that
    # might contain an accidental letter resembling a truth value.
    if re.search(r'[^TFU{},;\s]',text):return False
    return set(re.findall('[TFU]',text))==set(row['solutions'])

def correct_logic(text,expected,termination):
    value=' '.join(text.casefold().strip().rstrip('.!').split())
    allowed={'T':{'t','prawda','prawdziwe','tak'},'F':{'f','fałsz','fałszywe','nie'},'U':{'u','nie wiadomo','nieznane','brak danych'}}
    return termination=='model_eos' and value in allowed[expected]
