"""Exhaustively teach the finite operator domain, test unseen compositions."""
from pathlib import Path
import json,random,itertools,sys,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app/code')))
from manager.academic import truth
from joint_core import restore_joint
from logic_operator_joint import extend_logic_operator,restore_logic_operator,operator_vector,STATES,OPS
torch.set_num_threads(2);torch.manual_seed(2026102215);rng=random.Random(2026102215)
OUT=W/'logic-operator-matrix-v1';OUT.mkdir(exist_ok=True)
if (OUT/'report.json').exists():raise RuntimeError('Preserve prior result')
cp=torch.load(W/'math-solver-context-v2/candidate.pt',weights_only=True);model=extend_logic_operator(restore_joint(cp))
for p in model.parameters():p.requires_grad_(False)
immutable={k:v.clone() for k,v in model.state_dict().items() if not k.startswith('logic_operator.')}
rows=[]
for op in OPS:
    for a,b in ([(a,None) for a in STATES] if op=='NOT' else itertools.product(STATES,repeat=2)):
        rows.append({'operator':op,'left':a,'right':b,'answer':truth(op,a,b)})
x=torch.stack([operator_vector(r['operator'],r['left'],r['right']) for r in rows]);y=torch.tensor([STATES.index(r['answer']) for r in rows])
for p in model.logic_operator.parameters():p.requires_grad_(True)
optimizer=torch.optim.AdamW(model.logic_operator.parameters(),lr=.02,weight_decay=.0001)
for step in range(1,1501):
    loss=F.cross_entropy(model.logic_operator(x),y);optimizer.zero_grad(set_to_none=True);loss.backward();optimizer.step()
assert int((model.logic_operator(x).argmax(-1)==y).sum())==39
assert all(torch.equal(v,model.state_dict()[k]) for k,v in immutable.items())
torch.save(model.checkpoint(cp,step),OUT/'candidate.pt')
tests=[]
def build(depth):
    if depth==0 or rng.random()<.2:
        a=rng.choice(STATES);return a,a
    op=rng.choice(OPS);left,a=build(depth-1)
    if op=='NOT':return f'NOT ({left})',truth(op,a)
    right,b=build(depth-1);return f'({left} {op} {right})',truth(op,a,b)
seen=set()
while len(tests)<100:
    expression,answer=build(rng.choice([2,3,4]))
    if expression in seen or expression in STATES:continue
    seen.add(expression);tests.append({'expression':expression,'answer':answer})
legacy=json.loads((W/'logic-teacher-v1/dataset.json').read_text(encoding='utf-8'))['test']
summary={}
for group,items in [('atomic_rehearsal',[{'expression':('NOT '+r['left'] if r['operator']=='NOT' else f"{r['left']} {r['operator']} {r['right']}"),'answer':r['answer']} for r in rows]),('earlier_compositions',legacy),('fresh_nested',tests)]:
    output=[]
    for r in items:
        a=model.answer_logic(r.get('prompt',r['expression']));output.append({**r,**a,'exact':a['text']==r['answer']})
    assert all(r['exact'] for r in output),(group,[r for r in output if not r['exact']])
    (OUT/(group+'.json')).write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8');summary[group]={'correct':sum(r['exact'] for r in output),'n':len(output)}
for bad in ('T AND','(T OR F','T ; F',''):
    try:model.answer_logic(bad)
    except ValueError:pass
    else:raise AssertionError('Invalid syntax accepted')
restored=restore_logic_operator(torch.load(OUT/'candidate.pt',weights_only=True));assert restored.answer_logic('F OR F')==model.answer_logic('F OR F')
report={'summary':summary,'training_rows':39,'steps':1500,'operator_parameters':sum(p.numel() for p in model.logic_operator.parameters()),'scope':'All 39 operator input states were taught exhaustively. Held-out compositions test syntax and reuse of learned finite operators, not discovery of new rules or arbitrary natural-language reasoning.','inference_teacher':False,'syntax_parser_computes_truth':False,'ordinary_and_math_weights_unchanged':True,'roundtrip_exact':True,'parameters':sum(p.numel() for p in model.parameters()),'deployed':False}
(OUT/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
