"""Independent finite-set teacher and balanced prerequisite lessons.

Used only for teaching/evaluation. No runtime answer substitutions.
"""
import random,json,hashlib

RELATIONS=('membership','subset','equality','union','intersection','difference')
FORMULAS={
 'membership':'x należy do A wtedy i tylko wtedy, gdy x jest elementem A.',
 'subset':'A jest podzbiorem B wtedy i tylko wtedy, gdy każdy element A należy do B.',
 'equality':'A = B wtedy i tylko wtedy, gdy A jest podzbiorem B oraz B jest podzbiorem A. Kolejność i powtórzenia elementów nie zmieniają zbioru.',
 'union':'A ∪ B = {x : x należy do A lub x należy do B}. Suma zawiera elementy obu zbiorów bez powtórzeń.',
 'intersection':'A ∩ B = {x : x należy do A oraz x należy do B}. Część wspólna zawiera tylko elementy obu zbiorów.',
 'difference':'A \\ B = {x : x należy do A oraz x nie należy do B}. Różnica jest kierunkowa: A \\ B nie musi być równe B \\ A.'}

def format_set(values):return '{'+', '.join(sorted(values))+'}'

def evaluate_relation(kind,a,b=None,c=None,x=None):
    # None means missing information, never the empty set.
    if a is None or (kind!='membership' and b is None):return 'U'
    if kind=='membership':value=x in a
    elif kind=='subset':value=a<=b
    elif kind=='equality':value=a==b
    elif kind=='union':value=a|b==c
    elif kind=='intersection':value=a&b==c
    elif kind=='difference':value=a-b==c
    else:raise ValueError(kind)
    return 'T' if value else 'F'

def build_relations(split='dev',seed=261126,teach=False):
    rng=random.Random(seed)
    alphabet=list('abcdef') if split!='held' else list('ghijkl')
    rows=[]
    for index,kind in enumerate(RELATIONS):
        labels=list('TFU')*3+['TFU'[index%3]]
        for n,label in enumerate(labels):
            symbols=rng.sample(alphabet,6)
            a=set(symbols[:2]);b=set(symbols[1:3]);c=None;x=symbols[0]
            if kind=='membership':
                if label=='F':x=symbols[3]
                if label=='U':a=None
                question=f'Czy element {x} należy do zbioru A?'
            elif kind=='subset':
                if label=='T':b=a|{symbols[2]}
                if label=='U':b=None
                question='Czy zbiór A jest podzbiorem zbioru B?'
            elif kind=='equality':
                if label=='T':b=set(a)
                if label=='U':b=None
                question='Czy zbiory A i B są równe?'
            else:
                c={'union':a|b,'intersection':a&b,'difference':a-b}[kind]
                if label=='F':c=c^{symbols[4]}
                if label=='U':b=None
                question={'union':'Czy C jest sumą zbiorów A i B?',
                          'intersection':'Czy C jest częścią wspólną zbiorów A i B?',
                          'difference':'Czy C jest różnicą zbiorów A i B, czyli A \\ B?'}[kind]
            context='A = '+format_set(a)+'.' if a is not None else 'Nie podano elementów zbioru A.'
            if kind!='membership':context+=' B = '+format_set(b)+'.' if b is not None else ' Nie podano elementów zbioru B.'
            if c is not None:context+=' C = '+format_set(c)+'.'
            if teach:context=FORMULAS[kind]+' '+context
            question+=' Odpowiedz T (tak), F (nie) albo U (brak danych).'
            expected=evaluate_relation(kind,a,b,c,x)
            assert expected==label,(kind,label,a,b,c)
            rows.append(dict(id=f'{split}-set-{kind}-{n}',kind='set_relation',relation=kind,
                             context=context,question=question,answer=expected,answer_span=None,missing=False,
                             operands=dict(A=sorted(a) if a is not None else None,
                                           B=sorted(b) if b is not None else None,
                                           C=sorted(c) if c is not None else None,x=x)))
    rng.shuffle(rows)
    return rows

def semantic_key(row):
    relevant=('A','x') if row['relation']=='membership' else ('A','B') if row['relation'] in ('subset','equality') else ('A','B','C')
    operands={k:row['operands'][k] for k in relevant}
    return row['relation'],json.dumps(operands,sort_keys=True)

def relation_lessons():
    forbidden={semantic_key(r) for r in build_relations()}
    groups={v:[] for v in 'TFU'};seen=set(forbidden)
    for seed in range(261200,261700):
        for row in build_relations('train',seed,teach=True):
            key=semantic_key(row)
            if key in seen or len(groups[row['answer']])>=40:continue
            seen.add(key)
            row['id']='train-set-'+hashlib.sha256(repr(key).encode()).hexdigest()[:16]
            groups[row['answer']].append(row)
        if all(len(g)==40 for g in groups.values()):break
    assert all(len(g)==40 for g in groups.values())
    return [r for group in groups.values() for r in group]
