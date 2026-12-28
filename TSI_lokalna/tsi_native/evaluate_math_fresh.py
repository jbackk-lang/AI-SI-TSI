"""Fresh combinations after development; avoid seen commutative reversals."""
from pathlib import Path
import json,random,re,sys,torch,sympy as sp
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
torch.set_num_threads(2);rng=random.Random(2026102213);OUT=W/'math-solver-context-v2'
model=restore_joint(torch.load(OUT/'candidate.pt',weights_only=True));data=json.loads((W/'math-solver-student-v1/dataset.json').read_text(encoding='utf-8'))
def canonical(r):
    if r['family']=='arithmetic':
        m=re.fullmatch(r'(\d+)([+*-])(\d+)',r['expression']);a,b=int(m[1]),int(m[3]);op=m[2]
        if op in ('+','*'):a,b=sorted((a,b))
        return (r['family'],a,op,b)
    return r['family'],r['expression']
seen={canonical(r) for rows in data.values() for r in rows};pools={f:[] for f in ('arithmetic','fractions','equations')}
for a in range(21):
    for b in range(21):
        for op in ('+','-','*'):
            if op in ('+','*') and a>b:continue
            expr=f'{a}{op}{b}';r={'family':'arithmetic','expression':expr,'prompt':f'Oblicz: {a} {op} {b}. Podaj tylko wynik.','answer':str(sp.sympify(expr))}
            if canonical(r) not in seen:pools['arithmetic'].append(r)
for a in range(1,22):
    for b in range(2,22):
        r={'family':'fractions','expression':f'{a}/{b}','prompt':f'Skróć ułamek {a}/{b}. Podaj tylko wynik dokładny.','answer':str(sp.Rational(a,b))}
        if canonical(r) not in seen:pools['fractions'].append(r)
for a in range(1,7):
    for b in range(-10,11):
        for solution in range(-8,13):
            c=a*solution+b;expr=f'{a}*x{b:+d}={c}';r={'family':'equations','expression':expr,'prompt':f'Rozwiąż równanie {expr}. Podaj wynik jako x=liczba.','answer':f'x={solution}'}
            if canonical(r) not in seen:pools['equations'].append(r)
rows=[]
for family,pool in pools.items():rows+=rng.sample(pool,16)
(OUT/'fresh-test-manifest.json').write_text(json.dumps({'teacher':'SymPy','same_numeric_ranges':True,'canonical_overlap_with_previous_splits':False,'rows':rows},ensure_ascii=False,indent=2),encoding='utf-8')
outputs=[]
for i,r in enumerate(rows):
    a=model.answer_math(r['prompt']);outputs.append({**r,**a,'exact':a['text'].strip()==r['answer'].strip()})
    (OUT/'fresh-test.json').write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
    if (i+1)%16==0:print(json.dumps({'fresh_completed':i+1,'correct':sum(r['exact'] for r in outputs)}),flush=True)
summary={f:{'correct':sum(r['exact'] for r in outputs if r['family']==f),'n':16} for f in pools}
(OUT/'fresh-report.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');print(json.dumps(summary),flush=True)
