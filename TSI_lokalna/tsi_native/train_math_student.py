"""Exact SymPy teacher, disjoint expression splits, independent student inference."""
from pathlib import Path
import ast,json,random,sys,time,copy,torch
from fractions import Fraction
import sympy as sp
from torch.nn import functional as F
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from math_student_joint import extend_math_student,restore_math_student
from source_spans import SOURCE_PATTERN
torch.set_num_threads(2);torch.manual_seed(2026102209);rng=random.Random(2026102209)
OUT=W/'math-solver-student-v1';OUT.mkdir(exist_ok=True)
if (OUT/'protocol.json').exists():raise RuntimeError('Preserve earlier run')
cp=torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True);model=extend_math_student(restore_joint(cp));tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]')]
tree=ast.parse((W/'train_error_corrector.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='pack'],type_ignores=[]),'helpers','exec'))
x_symbol=sp.Symbol('x');pools={'arithmetic':[],'fractions':[],'equations':[]}
for a in range(21):
    for b in range(21):
        for operator in ('+','-','*'):
            value={'+':sp.Integer(a)+b,'-':sp.Integer(a)-b,'*':sp.Integer(a)*b}[operator]
            pools['arithmetic'].append({'family':'arithmetic','expression':f'{a}{operator}{b}','prompt':f'Oblicz: {a} {operator} {b}. Podaj tylko wynik.','answer':str(value),'verification':True})
for a in range(1,22):
    for b in range(2,22):
        value=sp.Rational(a,b);check=Fraction(a,b);assert (int(sp.numer(value)),int(sp.denom(value)))==(check.numerator,check.denominator)
        pools['fractions'].append({'family':'fractions','expression':f'{a}/{b}','prompt':f'Skróć ułamek {a}/{b}. Podaj tylko wynik dokładny.','answer':str(value),'verification':True})
for a in range(1,7):
    for b in range(-10,11):
        for solution in range(-8,13):
            c=a*solution+b;eq=sp.Eq(a*x_symbol+b,c);solved=sp.solve(eq,x_symbol);assert solved==[solution] and bool(eq.subs(x_symbol,solution))
            expr=f'{a}*x{b:+d}={c}'
            pools['equations'].append({'family':'equations','expression':expr,'prompt':f'Rozwiąż równanie {expr}. Podaj wynik jako x=liczba.','answer':f'x={solution}','verification':True})
splits={k:[] for k in ('train','dev','test')}
for family,rows in pools.items():
    rng.shuffle(rows)
    for split,start,n in [('train',0,256),('dev',256,16),('test',272,24)]:splits[split]+=rows[start:start+n]
assert all(len({(r['family'],r['expression']) for r in rows})==len(rows) for rows in splits.values())
assert not {(r['family'],r['expression']) for r in splits['train']}&{(r['family'],r['expression']) for r in splits['dev']+splits['test']}
(OUT/'dataset.json').write_text(json.dumps(splits,ensure_ascii=False,indent=2),encoding='utf-8')
for p in model.parameters():p.requires_grad_(False)
immutable={k:v.clone() for k,v in model.state_dict().items() if not k.startswith('math_adapters.')}
@torch.inference_mode()
def cache(rows):
    out=[]
    for i in range(0,len(rows),8):
        batch=rows[i:i+8];xx,y,p,g,label=pack(batch);first,second=model.math_features(xx,p,g)
        for j,r in enumerate(batch):
            valid=y[j]!=-100;out.append((first[j,valid].clone(),second[j,valid].clone(),y[j,valid].clone()))
    return out
cached={}
for name,rows in [('train',splits['train']),('dev',splits['dev'])]:
    cached[name]=[tuple(v.clone() for v in row) for row in cache(rows)];print(json.dumps({'cached':name,'n':len(rows)}),flush=True)
def loss(rows):
    first,second,y=[torch.cat([r[j] for r in rows],0) for j in (0,1,2)]
    return F.cross_entropy(model.math_logits(first,second),y)
@torch.inference_mode()
def assess(rows):return sum(float(loss(rows[i:i+16]))*len(rows[i:i+16]) for i in range(0,len(rows),16))/len(rows)
def evaluate(rows):
    outputs=[]
    for i,r in enumerate(rows):
        a=model.answer_math(r['prompt']);outputs.append({**r,**a,'exact':a['text'].strip()==r['answer'].strip()})
        if (i+1)%12==0:print(json.dumps({'evaluated':i+1,'correct':sum(r['exact'] for r in outputs)}),flush=True)
    return outputs
baseline=assess(cached['dev']);protocol={'teacher':'SymPy '+sp.__version__,'train':len(splits['train']),'dev':len(splits['dev']),'test':len(splits['test']),'steps':800,'baseline_dev_loss':baseline,'training':'Two learned mathematical residual readouts over representations of the two preserved native cores. Both H512/native backbones and ordinary source readout frozen.','inference_solver':False,'test_used_for_gradients_or_selection':False,'entry_point':'answer_math; not yet routed in ordinary chat or deployed to panels','deployed':False}
(OUT/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');print(json.dumps(protocol),flush=True)
for p in model.math_adapters.parameters():p.requires_grad_(True)
optimizer=torch.optim.AdamW(model.math_adapters.parameters(),lr=.001,weight_decay=.001)
best=baseline;state=copy.deepcopy(model.math_adapters.state_dict());selected=0;history=[];started=time.monotonic()
for step in range(1,801):
    rows=rng.sample(cached['train'],16);value=loss(rows);optimizer.zero_grad(set_to_none=True)
    if not torch.isfinite(value):raise RuntimeError('Nonfinite math loss')
    value.backward();torch.nn.utils.clip_grad_norm_(model.math_adapters.parameters(),1);optimizer.step()
    if step%100==0:
        dl=assess(cached['dev']);entry={'step':step,'dev_loss':dl,'seconds':round(time.monotonic()-started,1)};history.append(entry)
        if dl<best:best=dl;selected=step;state=copy.deepcopy(model.math_adapters.state_dict())
        torch.save(model.checkpoint(cp,step),OUT/'last.pt');torch.save({'step':step,'optimizer':optimizer.state_dict(),'rng':rng.getstate()},OUT/'optimizer.pt')
        (OUT/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(entry),flush=True)
model.math_adapters.load_state_dict(state);model.eval();assert all(torch.equal(v,model.state_dict()[k]) for k,v in immutable.items())
torch.save(model.checkpoint(cp,selected),OUT/'candidate.pt');outputs=evaluate(splits['test']);(OUT/'test.json').write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
summary={family:{'correct':sum(r['exact'] for r in outputs if r['family']==family),'n':sum(r['family']==family for r in outputs)} for family in pools}
restored=restore_math_student(torch.load(OUT/'candidate.pt',weights_only=True));sample=splits['dev'][0]['prompt'];assert restored.answer_math(sample)==model.answer_math(sample)
facts=json.loads((W/'dual-correction-curriculum-v1/dataset.json').read_text(encoding='utf-8'))['previous_test'];recall=[]
for r in facts:
    a=model.answer(r['prompt'],max_new_tokens=110);recall.append({**r,**a,'exact':a['text'].strip()==r['answer'].strip()})
(OUT/'ordinary-recall.json').write_text(json.dumps(recall,ensure_ascii=False,indent=2),encoding='utf-8')
report={'summary':summary,'selected_step':selected,'protocol':protocol,'history':history,'ordinary_weights_unchanged':True,'ordinary_recall':{'correct':sum(r['exact'] for r in recall),'n':len(recall)},'roundtrip_exact':True,'parameters':sum(p.numel() for p in model.parameters()),'deployed':False}
(OUT/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
