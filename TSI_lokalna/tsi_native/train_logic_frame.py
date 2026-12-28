"""Balanced atomic rehearsal with explicit expression roles, no answer lookup."""
from pathlib import Path
import json,random,sys,time,copy,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from logic_frame_joint import frame_logic,restore_logic_frame
torch.set_num_threads(2);torch.manual_seed(2026102214);rng=random.Random(2026102214)
OUT=W/'logic-frame-v2';OUT.mkdir(exist_ok=True)
if (OUT/'protocol.json').exists():raise RuntimeError('Preserve previous run')
cp=torch.load(W/'logic-teacher-v1/candidate.pt',weights_only=True);model=frame_logic(restore_joint(cp));tok=model._tokenizer
data=json.loads((W/'logic-teacher-v1/dataset.json').read_text(encoding='utf-8'));codes={'T':0,'F':1,'U':2}
def encode(rows):
    ids=[[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(r['prompt']).ids+[tok.token_to_id('[ASSISTANT]')] for r in rows]
    p=torch.tensor([len(v) for v in ids]);x=torch.full((len(ids),int(p.max())),tok.token_to_id('[PAD]'),dtype=torch.long)
    for i,v in enumerate(ids):x[i,:len(v)]=torch.tensor(v)
    return x,p
for p in model.parameters():p.requires_grad_(False)
immutable={k:v.clone() for k,v in model.state_dict().items() if not k.startswith('logic_')}
@torch.inference_mode()
def cache(rows):
    out=[]
    for start in range(0,len(rows),8):
        batch=rows[start:start+8];x,p=encode(batch);features=model.logic_features(x,p)
        for i,r in enumerate(batch):out.append((features[0][0][i,:p[i]].clone(),features[1][0][i,:p[i]].clone(),features[0][1][i].clone(),features[1][1][i].clone(),features[0][2][i,:p[i]].clone(),codes[r['answer']],codes[r['inner']]))
    return out
cached={}
for split in ('train','dev'):
    cached[split]=[tuple(v.clone() if isinstance(v,torch.Tensor) else v for v in row) for row in cache(data[split])];print(json.dumps({'cached':split,'n':len(data[split])}),flush=True)
def objective(rows,auxiliary=True):
    p=torch.tensor([len(r[0]) for r in rows]);n=int(p.max());features=[];mask=torch.zeros(len(rows),n,dtype=torch.bool)
    for i,r in enumerate(rows):mask[i,:p[i]]=r[4]
    for j in (0,1):
        emb=torch.zeros(len(rows),n,192)
        for i,r in enumerate(rows):emb[i,:p[i]]=r[j]
        features.append((emb,torch.stack([r[j+2] for r in rows]),mask))
    logits,aux=model.logic_logits(features,p,return_aux=True);label=torch.tensor([r[5] for r in rows]);inner=torch.tensor([r[6] for r in rows]);value=F.cross_entropy(logits,label)
    return value+.15*sum(F.cross_entropy(v,inner) for v in aux) if auxiliary else value
@torch.inference_mode()
def assess(rows):
    model.eval();return sum(float(objective(rows[i:i+16],False))*len(rows[i:i+16]) for i in range(0,len(rows),16))/len(rows)
atomic=cached['train'][:39];composite=cached['train'][39:]
baseline=assess(cached['dev']);protocol={'steps':400,'batch':'8 atomic-table repetitions + 8 composite expressions','expression_role_mask':'Only the span between the last instruction colon and following period, plus answer query token, supplies attention keys. Full native summaries retained. No truth values are computed by this mask.','baseline_dev_nll':baseline,'test_used_for_gradients_or_selection':False,'deployed':False}
(OUT/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');print(json.dumps(protocol),flush=True)
params=[]
for n,p in model.named_parameters():
    if n.startswith('logic_'):p.requires_grad_(True);params.append(p)
optimizer=torch.optim.AdamW(params,lr=.0002,weight_decay=.001);best=baseline;selected=0;state={k:v.clone() for k,v in model.state_dict().items() if k.startswith('logic_')};history=[];started=time.monotonic()
for step in range(1,401):
    model.logic_encoders.train();value=objective(rng.sample(atomic,8)+rng.sample(composite,8));optimizer.zero_grad(set_to_none=True);value.backward();torch.nn.utils.clip_grad_norm_(params,1);optimizer.step()
    if step%100==0:
        dl=assess(cached['dev']);al=assess(atomic);entry={'step':step,'dev_loss':dl,'atomic_loss':al,'seconds':round(time.monotonic()-started,1)};history.append(entry)
        if dl<best:best=dl;selected=step;state={k:v.clone() for k,v in model.state_dict().items() if k.startswith('logic_')}
        torch.save(model.checkpoint(cp,step),OUT/'last.pt');(OUT/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(entry),flush=True)
weights=model.state_dict();weights.update(state);model.load_state_dict(weights);model.eval();assert all(torch.equal(v,model.state_dict()[k]) for k,v in immutable.items())
torch.save(model.checkpoint(cp,selected),OUT/'candidate.pt');summary={}
for split in ('atomic_check','test'):
    outputs=[]
    for r in data[split]:
        a=model.answer_logic(r['prompt']);outputs.append({**r,**a,'exact':a['text']==r['answer']})
    (OUT/(split+'.json')).write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8');summary[split]={'correct':sum(r['exact'] for r in outputs),'n':len(outputs)}
restored=restore_logic_frame(torch.load(OUT/'candidate.pt',weights_only=True));assert restored.answer_logic(data['dev'][0]['prompt'])==model.answer_logic(data['dev'][0]['prompt'])
report={'summary':summary,'selected_step':selected,'protocol':protocol,'history':history,'ordinary_weights_unchanged':True,'roundtrip_exact':True,'deployed':False}
(OUT/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
