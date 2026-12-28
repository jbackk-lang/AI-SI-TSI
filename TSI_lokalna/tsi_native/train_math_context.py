"""Solver supervises numeric roles and output; ordinary TSI path is preserved."""
from pathlib import Path
import ast,json,random,re,sys,time,copy,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from math_student_joint import MathStudentJoint
from math_context_joint import extend_math_context,restore_math_context
from source_spans import SOURCE_PATTERN
torch.set_num_threads(2);torch.manual_seed(2026102210);rng=random.Random(2026102210)
OUT=W/'math-solver-context-v2';OUT.mkdir(exist_ok=True)
if (OUT/'protocol.json').exists():raise RuntimeError('Preserve prior attempt')
cp=torch.load(W/'math-solver-student-v1/candidate.pt',weights_only=True);model=extend_math_context(restore_joint(cp));tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]')]
tree=ast.parse((W/'train_error_corrector.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='pack'],type_ignores=[]),'helpers','exec'))
data=json.loads((W/'math-solver-student-v1/dataset.json').read_text(encoding='utf-8'))
def roles(row):
    expr=row['expression'];family=row['family']
    if family=='arithmetic':
        m=re.fullmatch(r'(\d+)([+*-])(\d+)',expr);a,b,c=int(m[1]),int(m[3]),0;op={'+':0,'-':1,'*':2}[m[2]]
    elif family=='fractions':a,b=map(int,expr.split('/'));c=0;op=3
    else:
        m=re.fullmatch(r'(\d+)\*x([+-]\d+)=(-?\d+)',expr);a,b,c=map(int,m.groups());op=4
    return torch.tensor([a/21,b/21,c/100],dtype=torch.float32),op
for p in model.parameters():p.requires_grad_(False)
allowed=('math_adapters.','math_input_encoders.','math_input_projections.','math_role_heads.')
immutable={k:v.clone() for k,v in model.state_dict().items() if not k.startswith(allowed)}
@torch.inference_mode()
def cache(rows):
    result=[]
    for start in range(0,len(rows),8):
        batch=rows[start:start+8];x,y,p,g,label=pack(batch);first,second=MathStudentJoint.math_features(model,x,p,g)
        for i,r in enumerate(batch):
            n=pack([r])[0].shape[1];values,op=roles(r)
            result.append((x[i,:n].clone(),y[i,:n].clone(),int(p[i]),first[i,:n].clone(),second[i,:n].clone(),values,op))
    return result
cached={}
for split in ('train','dev'):
    cached[split]=[tuple(v.clone() if isinstance(v,torch.Tensor) else v for v in row) for row in cache(data[split])];print(json.dumps({'cached':split,'n':len(data[split])}),flush=True)
def objective(rows,auxiliary=True):
    n=max(len(r[0]) for r in rows);b=len(rows);x=torch.full((b,n),pad,dtype=torch.long);y=torch.full_like(x,-100);first=torch.zeros(b,n,192);second=torch.zeros_like(first)
    for i,r in enumerate(rows):
        length=len(r[0]);x[i,:length]=r[0];y[i,:length]=r[1];first[i,:length]=r[3];second[i,:length]=r[4]
    out,latents=model.contextualize(first,second,x,return_latents=True)
    logits=model.math_logits(*out);nll=F.cross_entropy(logits.flatten(0,1),y.flatten(),ignore_index=-100)
    if not auxiliary:return nll
    p=torch.tensor([r[2]-1 for r in rows]);values=torch.stack([r[5] for r in rows]);op=torch.tensor([r[6] for r in rows]);aux=0
    for head,latent in zip(model.math_role_heads,latents):
        prediction=head(latent[torch.arange(b),p]);aux=aux+F.mse_loss(prediction[:,:3],values)+.2*F.cross_entropy(prediction[:,3:],op)
    return nll+.3*aux
@torch.inference_mode()
def assess(rows):
    model.eval();return sum(float(objective(rows[i:i+8],False))*len(rows[i:i+8]) for i in range(0,len(rows),8))/len(rows)
base=assess(cached['dev']);protocol={'steps':1000,'training':'Mathematical input transformers, operand/operator supervision from the solver, and mathematical readout on both halves. Ordinary native backbones/H512 and ordinary decoding unchanged.','baseline_dev_nll':base,'solver_used_at_inference':False,'split_limitations':'Same-range held-out expressions; commutative variants may occur in different splits. This is not an extrapolation benchmark.','test_used_for_gradients_or_selection':False,'deployed':False}
(OUT/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');print(json.dumps(protocol),flush=True)
params=[]
for name,p in model.named_parameters():
    if name.startswith(allowed):p.requires_grad_(True);params.append(p)
optimizer=torch.optim.AdamW(params,lr=.0005,weight_decay=.001);best=base;selected=0;state={k:v.clone() for k,v in model.state_dict().items() if k.startswith(allowed)};history=[];started=time.monotonic()
for step in range(1,1001):
    model.math_input_encoders.train();value=objective(rng.sample(cached['train'],16));optimizer.zero_grad(set_to_none=True)
    if not torch.isfinite(value):raise RuntimeError('Nonfinite math context loss')
    value.backward();torch.nn.utils.clip_grad_norm_(params,1);optimizer.step()
    if step%100==0:
        dl=assess(cached['dev']);entry={'step':step,'dev_nll':dl,'seconds':round(time.monotonic()-started,1)};history.append(entry)
        if dl<best:best=dl;selected=step;state={k:v.clone() for k,v in model.state_dict().items() if k.startswith(allowed)}
        torch.save(model.checkpoint(cp,step),OUT/'last.pt');torch.save({'step':step,'optimizer':optimizer.state_dict(),'rng':rng.getstate()},OUT/'optimizer.pt')
        (OUT/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(entry),flush=True)
weights=model.state_dict();weights.update(state);model.load_state_dict(weights);model.eval();assert all(torch.equal(v,model.state_dict()[k]) for k,v in immutable.items())
torch.save(model.checkpoint(cp,selected),OUT/'candidate.pt');outputs=[]
for i,r in enumerate(data['test']):
    a=model.answer_math(r['prompt']);outputs.append({**r,**a,'exact':a['text'].strip()==r['answer'].strip()})
    (OUT/'test.json').write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
    if (i+1)%12==0:print(json.dumps({'evaluated':i+1,'correct':sum(r['exact'] for r in outputs)}),flush=True)
summary={family:{'correct':sum(r['exact'] for r in outputs if r['family']==family),'n':sum(r['family']==family for r in outputs)} for family in ('arithmetic','fractions','equations')}
restored=restore_math_context(torch.load(OUT/'candidate.pt',weights_only=True));prompt=data['dev'][0]['prompt'];assert model.answer_math(prompt)==restored.answer_math(prompt)
report={'summary':summary,'selected_step':selected,'protocol':protocol,'history':history,'ordinary_weights_unchanged':True,'roundtrip_exact':True,'parameters':sum(p.numel() for p in model.parameters()),'deployed':False}
(OUT/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
