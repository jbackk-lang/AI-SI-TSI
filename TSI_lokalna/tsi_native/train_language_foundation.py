"""Broader local language training with actual-response retention and rollback."""
from pathlib import Path
import sys,json,time,random,hashlib
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
import torch
from torch.nn import functional as F
from joint_core import restore_joint
from dialogue_readout import DialogueReadout,hidden,answer
from learning_controller import LearningController
torch.set_num_threads(2);torch.manual_seed(20261023);rng=random.Random(20261023)
R=W/'language-foundation-training-20261023';R.mkdir(exist_ok=True)
if (R/'protocol.json').exists():raise RuntimeError('Preserve existing run')
D=W/'language-foundation-20261023';O=W/'open-dialogue-2026-10-21/generalization-2026-10-22-v1'
# Wait for the equal-budget experiment so training jobs do not contend.
while True:
 pair=W/'fresh-vs-continued-20261023/report.json'
 if pair.exists() and all(k in json.loads(pair.read_text(encoding='utf-8')) for k in ('continued','fresh_readout')):break
 (R/'status.json').write_text(json.dumps({'running':True,'phase':'waiting_for_equal_budget_comparison'}),encoding='utf-8')
 time.sleep(10)
cp=torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu');model=restore_joint(cp).eval()
for p in model.parameters():p.requires_grad_(False)
tok=model._tokenizer;bos,user,assistant,eos,pad=[tok.token_to_id(s) for s in ('[BOS]','[USER]','[ASSISTANT]','[EOS]','[PAD]')]
c=torch.load(O/'candidate.pt',weights_only=True,map_location='cpu');readout=DialogueReadout(c['width'],c['vocab'],model.cores[1].base.output.weight);readout.load_state_dict(c['weights'])
previous=json.loads((O/'report.json').read_text(encoding='utf-8'))
anchors=[{'prompt':r['prompt'],'answer':r['expected']} for r in previous['final_outputs'] if r['error']==0]
sets={s:json.loads((D/(s+'.json')).read_text(encoding='utf-8')) for s in ('train','dev','test')}
def encode(row):
 prefix=[bos,user]+tok.encode(row['prompt']).ids+[assistant];target=tok.encode(row['answer']).ids+[eos];seq=prefix+target
 if len(seq)>model.config['context']:return None
 return seq[:-1],[-100]*(len(prefix)-1)+target,len(prefix)
packed={s:[(r,encode(r)) for r in rows] for s,rows in sets.items()}
kept={s:[(r,p) for r,p in rows if p is not None] for s,rows in packed.items()}
anchor_packed=[encode(r) for r in anchors];assert all(p is not None for p in anchor_packed)
dev=[r for r,p in kept['dev'][:6]];test=[r for r,p in kept['test'][:10]]
protocol={'train_rows':len(kept['train']),'dev_rows':len(kept['dev']),'test_rows':len(kept['test']),'protected_responses':len(anchors),'trainable':'Dialogue readout; dual core preserved','source':'Local Polish dictionary','steps_per_window':30,'max_windows':3,'max_seconds':1800,'guard':'All protected responses exact; new development generation error cannot increase','automatic_deployment':False,'initial_checkpoint':str(O/'candidate.pt')}
(R/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(protocol),flush=True)
def loss(rows):
 n=max(len(p[0]) for p in rows);x=torch.full((len(rows),n),pad,dtype=torch.long);y=torch.full((len(rows),n),-100,dtype=torch.long);prefix=torch.tensor([p[2] for p in rows])
 for i,(ids,labels,_) in enumerate(rows):x[i,:len(ids)]=torch.tensor(ids);y[i,:len(labels)]=torch.tensor(labels)
 h=hidden(model,x,prefix,torch.zeros_like(x)).clone()
 return F.cross_entropy(readout(h).flatten(0,1),y.flatten(),ignore_index=-100)
def distance(a,b):
 prev=list(range(len(b)+1))
 for i,x in enumerate(a,1):
  row=[i]
  for j,y in enumerate(b,1):row.append(min(row[-1]+1,prev[j]+1,prev[j-1]+(x!=y)))
  prev=row
 return prev[-1]/max(1,len(a),len(b))
def replies(rows,phase):
 out=[];readout.eval()
 for i,r in enumerate(rows,1):
  text=answer(model,readout,r['prompt'],min(110,len(tok.encode(r['answer']).ids)+10));out.append(dict(r,generated=text,error=distance(tok.encode(text).ids,tok.encode(r['answer']).ids)))
  (R/'status.json').write_text(json.dumps({'running':True,'phase':phase,'checked':i,'total':len(rows)},ensure_ascii=False),encoding='utf-8')
 return out
initial_memory=replies(anchors,'initial_memory_check');assert all(r['error']==0 for r in initial_memory),'Starting checkpoint retention mismatch'
initial_dev=replies(dev,'initial_development');score=sum(r['error'] for r in initial_dev)/len(initial_dev)
optimizer=torch.optim.AdamW(readout.parameters(),lr=5e-5,weight_decay=.01);controller=LearningController(readout,optimizer,score,max_lr=5e-5)
start=time.monotonic();history=[];torch.save(c,R/'candidate.pt')
for window in range(1,4):
 if time.monotonic()-start>=1800 or (R/'STOP').exists():break
 controller.begin()
 for step in range(30):
  readout.train();batch=[p for r,p in rng.choices(kept['train'],k=4)]+rng.choices(anchor_packed,k=2);value=loss(batch)
  optimizer.zero_grad(set_to_none=True);value.backward();torch.nn.utils.clip_grad_norm_(readout.parameters(),1,error_if_nonfinite=True);optimizer.step()
  if step%10==9:print(json.dumps({'window':window,'step':step+1,'nll':float(value.detach())}),flush=True)
 memory=replies(anchors,'memory_check');current=replies(dev,'development_check');observed=sum(r['error'] for r in current)/len(current)
 forgotten=[r for r in memory if r['error']!=0];event=controller.finish(observed,constraints_ok=not forgotten)
 event.update(window=window,forgotten=len(forgotten),memory_outputs=memory,dev_outputs=current);history.append(event)
 if event['accepted']:torch.save({**c,'weights':readout.state_dict(),'training_mode':'local_language_foundation'},R/'candidate.pt')
 (R/'history.json').write_text(json.dumps(history,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in event.items() if k not in ('memory_outputs','dev_outputs')}),flush=True)
final_test=replies(test,'final_test');(R/'report.json').write_text(json.dumps({'protocol':protocol,'initial_dev':initial_dev,'history':history,'final_test':final_test,'deployed':False},ensure_ascii=False,indent=2),encoding='utf-8')
(R/'status.json').write_text(json.dumps({'running':False,'completed':True,'accepted':controller.accepted,'rolled_back':controller.rejected,'protected':len(anchors),'retained_dev_error':controller.score}),encoding='utf-8')
