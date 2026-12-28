"""Resolve tied development accuracy using uncertainty decisions and loss.

Held answers never enter the selection key. The last trained state is preserved
by the trainer so a tied exact-score checkpoint need not be discarded blindly.
"""
from pathlib import Path
import hashlib,json,torch,sys
from torch.nn import functional as F
from entry_memory_runtime import restore_entry_runtime,entry_token_weights,entry_evidence_features
from source_role_groups import source_role_groups
W=Path(__file__).resolve().parent;R=Path(sys.argv[1]) if len(sys.argv)>1 else W/'source-uncertainty-training-20261025-v1';torch.set_num_threads(2)
base=torch.load(R/'candidate.pt',weights_only=True,map_location='cpu');runtime,guard=restore_entry_runtime(base)
source=runtime.encoders.eval().requires_grad_(False);source.coupling_enabled=False;decoder=runtime.decoder.eval().requires_grad_(False)
tok=runtime.tokenizer;st=source._tokenizer;data=json.loads((R/'data.json').read_text(encoding='utf-8'));dev=data['dev']
recent=json.loads((W/'source-contrast-20261025-v1/data.json').read_text(encoding='utf-8'))['train']+json.loads((W/'pairwise-meaning-20261025-v1/data.json').read_text(encoding='utf-8'))['train'][:16]
for row in recent:row['evidence_scope']=True
choices={a:tok.encode(a).ids[0] for a in ('Budowla.','Mechanizm.','Doprecyzuj znaczenie.')};cache={}
def prepared(row):
 key=row['prompt'],row['decoder_prompt'],row['answer'],row.get('evidence_scope',False)
 if key not in cache:
  enc=st.encode(row['prompt']);x=torch.tensor([[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]])
  p=torch.tensor([x.shape[1]]);g=torch.tensor([source_role_groups(row['prompt'],enc)])
  h=[c.represent(x,p,g)[1] for c in source.cores];memory=torch.cat(h,1)
  route=entry_token_weights(source,decoder.entry_address,x,p);route=torch.cat((route,route),1).unsqueeze(-1)
  memory=memory+decoder.entry_memory_projection(memory)*route
  summary,coverage=entry_evidence_features(source,decoder.entry_address,x,p,include_scope=True,evidence_scope=row.get('evidence_scope',False),include_absence=base.get('entry_evidence_absence_feature',False));coverage=torch.cat((coverage,coverage),1).unsqueeze(-1)
  valid=torch.ones_like(x,dtype=torch.bool);valid[:,:2]=False;valid[:,-1]=False;pad=~torch.cat((valid,valid),1)
  prefix=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(row['decoder_prompt']).ids+[tok.token_to_id('[ASSISTANT]')]
  gold=torch.tensor(tok.encode(row['answer']).ids+[tok.token_to_id('[EOS]')]);ids=torch.tensor([prefix+gold[:-1].tolist()])
  cache[key]=memory,summary,coverage,pad,ids,gold,len(prefix)-1
 return cache[key]
@torch.no_grad()
def evaluate(rows):
 hits=[];losses=[];uncertain_losses=[];unsafe=0;clarifications=0
 for row in rows:
  memory,summary,coverage,pad,ids,gold,start=prepared(row)
  layer=decoder.entry_evidence_projection
  if getattr(decoder,'entry_evidence_absence_global',False):
   local=F.linear(summary[:,:-1],layer.weight[:,:-1]);absence=summary[:,-1,None]*layer.weight[:,-1]
   memory=memory+local[:,None,:]*coverage+absence[:,None,:]*(~pad)[:,:,None]
  else:memory=memory+layer(summary)[:,None,:]*coverage
  z=decoder(ids,memory,pad)[0,start:];hit=bool(torch.equal(z.argmax(-1),gold));hits.append(hit)
  weights=torch.ones_like(gold,dtype=z.dtype);weights[:len(tok.encode(row['answer'].split()[0]).ids)]=3;weights[0]=6
  losses.append(float((F.cross_entropy(z,gold,reduction='none')*weights).sum()/weights.sum()))
  if row['answer']=='Doprecyzuj znaczenie.':
   uncertain_losses.append(losses[-1])
   unsafe+=int(int(z[0].argmax()) in (choices['Budowla.'],choices['Mechanizm.']));clarifications+=hit
 return dict(correct=sum(hits),total=len(rows),correct_clarifications=clarifications,unsafe_first_decisions=unsafe,weighted_loss=sum(losses)/len(losses),clarification_weighted_loss=sum(uncertain_losses)/len(uncertain_losses) if uncertain_losses else 0.,hits=hits)
selected=evaluate(dev);assert evaluate(recent)['correct']==20
last=torch.load(R/'last-unselected-evidence.pt',weights_only=True,map_location='cpu');decoder.entry_evidence_projection.load_state_dict(last['weights'])
last_metrics=evaluate(dev);last_recent=evaluate(recent);preserved=all(not old or new for old,new in zip(selected['hits'],last_metrics['hits']))
key=lambda m:(m['correct'],m['correct_clarifications'],-m['unsafe_first_decisions'],-m['weighted_loss'])
use_last=preserved and last_recent['correct']==20 and key(last_metrics)>key(selected)
if use_last:
 cp={**base,'generator_weights':{k:v.detach().cpu().clone() for k,v in decoder.state_dict().items()},'selected_training_step':last['step']}
 path=R/'selected-candidate.pt';torch.save(cp,path)
else:
 path=R/'candidate.pt';decoder.load_state_dict(base['generator_weights'],strict=True)
report=dict(method='Development exact score, correct clarification, fewer unsafe first decisions, then decisive-token loss; individual previous correct development answers preserved',prior=selected,last=last_metrics,last_recent_correct=last_recent['correct'],last_preserves_previous_correct=preserved,selected_last=use_last,checkpoint=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),selected_step=last['step'] if use_last else json.loads((R/'result.json').read_text())['selected_step'],held_used_for_selection=False,production_changed=False)
(R/'selection-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
if use_last:
 answers=[]
 for i,row in enumerate(data['held']):
  text=runtime.answer(row['prompt'],decoder_text=row['decoder_prompt'],max_new_tokens=32,evidence_scope=True)['text']
  answers.append(dict(question=row['question'],sources=row['sources'],expected=row['answer'],answer=text,exact=text==row['answer']))
  (R/'selected-held-answers.json').write_text(json.dumps(answers,ensure_ascii=False,indent=2),encoding='utf-8')
  if (i+1)%7==0:print(json.dumps(dict(phase='selected_held',done=i+1,total=len(data['held']))),flush=True)
else:answers=json.loads((R/'held-after.json').read_text(encoding='utf-8'))
report['held_correct']=sum(r['exact'] for r in answers);report['held_total']=len(answers);report['unsafe_definite_on_unknown']=sum(r['expected']=='Doprecyzuj znaczenie.' and r['answer'] in ('Budowla.','Mechanizm.') for r in answers);report['correct_clarifications']=sum(r['expected']=='Doprecyzuj znaczenie.' and r['exact'] for r in answers)
assert guard.verify();(R/'selection-audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
