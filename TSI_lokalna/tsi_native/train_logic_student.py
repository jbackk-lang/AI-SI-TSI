"""Learn atomic and two-step strong-Kleene logic from validator teacher tables."""
from pathlib import Path
import json,random,itertools,sys,time,copy,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app/code')))
from manager.academic import truth
from joint_core import restore_joint
from logic_student_joint import extend_logic,restore_logic_student
torch.set_num_threads(2);torch.manual_seed(2026102211);rng=random.Random(2026102211)
OUT=W/'logic-teacher-v1';OUT.mkdir(exist_ok=True)
if (OUT/'protocol.json').exists():raise RuntimeError('Preserve earlier run')
cp=torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True);model=extend_logic(restore_joint(cp));tok=model._tokenizer
states=['T','F','U'];codes={s:i for i,s in enumerate(states)};ops=['AND','OR','IMPLIES','EQUIV'];atomic=[];composite=[]
templates=['Logika trójstanowa: {e}. Podaj T, F albo U.','Oblicz w logice Kleene’a: {e}. Wynik: T/F/U.','T=prawda, F=fałsz, U=nieznane. Oceń: {e}.']
def row(expr,value,inner,index):return {'expression':expr,'prompt':templates[index%3].format(e=expr),'answer':value,'inner':inner}
for op in ops:
    for a,b in itertools.product(states,repeat=2):atomic.append(row(f'{a} {op} {b}',truth(op,a,b),truth(op,a,b),len(atomic)))
for a in states:atomic.append(row(f'NOT {a}',truth('NOT',a),truth('NOT',a),len(atomic)))
for left,right in itertools.product(ops,repeat=2):
    for a,b,c in itertools.product(states,repeat=3):
        inner=truth(left,a,b);composite.append(row(f'({a} {left} {b}) {right} {c}',truth(right,inner,c),inner,len(composite)))
rng.shuffle(composite);data={'train':atomic+composite[:256],'dev':composite[256:288],'test':composite[288:336],'atomic_check':atomic}
assert not {r['expression'] for r in data['train']}&{r['expression'] for r in data['dev']+data['test']}
(OUT/'dataset.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
def encode(rows):
    ids=[[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(r['prompt']).ids+[tok.token_to_id('[ASSISTANT]')] for r in rows]
    p=torch.tensor([len(x) for x in ids]);x=torch.full((len(ids),max(p).item()),tok.token_to_id('[PAD]'),dtype=torch.long)
    for i,v in enumerate(ids):x[i,:len(v)]=torch.tensor(v)
    return x,p
for p in model.parameters():p.requires_grad_(False)
immutable={k:v.clone() for k,v in model.state_dict().items() if not k.startswith('logic_')}
@torch.inference_mode()
def cache(rows):
    output=[]
    for start in range(0,len(rows),8):
        batch=rows[start:start+8];x,p=encode(batch);features=model.logic_features(x,p)
        for i,r in enumerate(batch):output.append(tuple([features[j][0][i,:p[i]].clone() for j in (0,1)]+[features[j][1][i].clone() for j in (0,1)]+[codes[r['answer']],codes[r['inner']]]))
    return output
cached={}
for split in ('train','dev'):
    cached[split]=[tuple(v.clone() if isinstance(v,torch.Tensor) else v for v in row) for row in cache(data[split])];print(json.dumps({'cached_logic':split,'n':len(data[split])}),flush=True)
def objective(rows,auxiliary=True):
    p=torch.tensor([len(r[0]) for r in rows]);n=int(p.max());features=[]
    for j in (0,1):
        emb=torch.zeros(len(rows),n,192)
        for i,r in enumerate(rows):emb[i,:p[i]]=r[j]
        features.append((emb,torch.stack([r[j+2] for r in rows])))
    logits,aux=model.logic_logits(features,p,return_aux=True);label=torch.tensor([r[4] for r in rows]);inner=torch.tensor([r[5] for r in rows])
    loss=F.cross_entropy(logits,label)
    return loss+.15*sum(F.cross_entropy(v,inner) for v in aux) if auxiliary else loss
@torch.inference_mode()
def assess(rows):
    model.eval();return sum(float(objective(rows[i:i+16],False))*len(rows[i:i+16]) for i in range(0,len(rows),16))/len(rows)
base=assess(cached['dev']);protocol={'teacher':'Validator strong Kleene truth tables','steps':700,'train_n':len(data['train']),'dev_n':len(data['dev']),'test_n':len(data['test']),'atomic_tables_rehearsed':len(atomic),'baseline_dev_loss':base,'test_scope':'Held-out two-operation expressions over known T/F/U states and operators; not arbitrary logical proofs.','inference_teacher':False,'ordinary_weights_frozen':True,'deployed':False}
(OUT/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');print(json.dumps(protocol),flush=True)
params=[]
for name,p in model.named_parameters():
    if name.startswith('logic_'):p.requires_grad_(True);params.append(p)
optimizer=torch.optim.AdamW(params,lr=.0005,weight_decay=.001);best=base;selected=0;state={k:v.clone() for k,v in model.state_dict().items() if k.startswith('logic_')};history=[];started=time.monotonic()
for step in range(1,701):
    model.logic_encoders.train();value=objective(rng.sample(cached['train'],16));optimizer.zero_grad(set_to_none=True);value.backward();torch.nn.utils.clip_grad_norm_(params,1);optimizer.step()
    if step%100==0:
        dl=assess(cached['dev']);entry={'step':step,'dev_loss':dl,'seconds':round(time.monotonic()-started,1)};history.append(entry)
        if dl<best:best=dl;selected=step;state={k:v.clone() for k,v in model.state_dict().items() if k.startswith('logic_')}
        torch.save(model.checkpoint(cp,step),OUT/'last.pt');(OUT/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(entry),flush=True)
weights=model.state_dict();weights.update(state);model.load_state_dict(weights);model.eval();assert all(torch.equal(v,model.state_dict()[k]) for k,v in immutable.items())
torch.save(model.checkpoint(cp,selected),OUT/'candidate.pt');summaries={}
for split in ('atomic_check','test'):
    outputs=[]
    for r in data[split]:
        a=model.answer_logic(r['prompt']);outputs.append({**r,**a,'exact':a['text']==r['answer']})
    (OUT/(split+'.json')).write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8');summaries[split]={'correct':sum(r['exact'] for r in outputs),'n':len(outputs)}
restored=restore_logic_student(torch.load(OUT/'candidate.pt',weights_only=True));assert restored.answer_logic(data['dev'][0]['prompt'])==model.answer_logic(data['dev'][0]['prompt'])
report={'summary':summaries,'selected_step':selected,'protocol':protocol,'history':history,'ordinary_weights_unchanged':True,'roundtrip_exact':True,'deployed':False}
(OUT/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
