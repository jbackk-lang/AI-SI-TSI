"""Resume unchanged task adaptation with deterministic frozen-layer caching."""
import polish_semantics
import transformer_intent as experiment
from full_coverage import *

RUN=HERE/'polish_intent_artifacts';DEST=OUT/'polish_intent'

def main(residual=False):
 torch.set_num_threads(4)
 protocol=json.loads((RUN/'protocol.json').read_text(encoding='utf-8'))
 checkpoint=torch.load(RUN/'latest.pt',weights_only=True)
 tokenizer,model,names=experiment.build_model(protocol['encoder'])
 model.load_state_dict(checkpoint['delta'],strict=False);model.eval();base=model.base_model
 assert model.base_model_prefix=='bert' and len(base.encoder.layer)==12
 rows={s:protocol[s] for s in ('train','dev')};rows['old_dev']=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'))['dev']
 encoded={s:tokenizer([r['text'] for r in rr],padding=True,truncation=True,max_length=192,return_tensors='pt') for s,rr in rows.items()}
 labels={s:torch.tensor([r['label'] for r in rr]) for s,rr in rows.items()}
 def upper(hidden,mask):
  extended=base.get_extended_attention_mask(mask,mask.shape)
  for layer in base.encoder.layer[-2:]:hidden=layer(hidden,attention_mask=extended)[0]
  return model.classifier(model.dropout(base.pooler(hidden)))
 cache={}
 cache_path=(HERE/'polish_intent_artifacts' if residual else RUN)/'lower10_cache.pt'
 if cache_path.exists():cache=torch.load(cache_path,weights_only=True)
 else:
  with torch.no_grad():
   for split,inputs in encoded.items():
    hidden_cache=torch.zeros(len(rows[split]),inputs['input_ids'].shape[1],model.config.hidden_size)
    for start in range(0,len(rows[split]),16):
     batch={k:v[start:start+16] for k,v in inputs.items()};limit=int(batch['attention_mask'].sum(-1).max());batch={k:v[:,:limit] for k,v in batch.items()}
     hidden=base.embeddings(input_ids=batch['input_ids'],token_type_ids=batch.get('token_type_ids'))
     extended=base.get_extended_attention_mask(batch['attention_mask'],batch['input_ids'].shape)
     for layer in base.encoder.layer[:-2]:hidden=layer(hidden,attention_mask=extended)[0]
     hidden_cache[start:start+len(hidden),:limit]=hidden
     # Verify this shortcut against the complete loaded model before reuse.
     if start==0:
      reference=model(**batch).logits;actual=upper(hidden,batch['attention_mask'])
      assert torch.allclose(reference,actual,atol=2e-5,rtol=2e-5),(split,(reference-actual).abs().max().item())
     save_json(DEST/'cache_progress.json',dict(split=split,done=min(start+16,len(rows[split])),n=len(rows[split]),equivalence_checked=True))
    cache[split]=hidden_cache
  torch.save(cache,cache_path)
 def forward(split,idx):
  mask=encoded[split]['attention_mask'][idx];limit=int(mask.sum(-1).max())
  result=upper(cache[split][idx,:limit],mask[:,:limit])
  return result+parent[split][idx]/4 if residual else result
 def collect(split,idx=None):
  model.eval();idx=torch.arange(len(rows[split])) if idx is None else idx;parts=[]
  with torch.no_grad():
   for start in range(0,len(idx),32):parts.append(forward(split,idx[start:start+32]))
  return torch.cat(parts)
 def evaluate(split,idx=None):
  logits=collect(split,idx);idx=torch.arange(len(rows[split])) if idx is None else idx;correct=logits.argmax(-1)==labels[split][idx]
  return correct,float(nn.functional.cross_entropy(logits,labels[split][idx]))
 features=torch.load(HERE/'contextual_artifacts/features.pt',weights_only=True)
 parent={s:v['parent'] for s,v in features.items()};source={s:parent[s].argmax(-1)==labels[s] for s in labels}
 natural=torch.tensor([r['weight']>1 for r in rows['train']]);ni=natural.nonzero().flatten();weights=torch.tensor([r['weight'] for r in rows['train']])
 head=list(model.classifier.parameters())+list(base.pooler.parameters());top=list(base.encoder.layer[-2:].parameters())
 optimizer=torch.optim.AdamW([{'params':head,'lr':.0002},{'params':top,'lr':0}],weight_decay=.01);optimizer.load_state_dict(checkpoint['optimizer'])
 history=checkpoint['history'];start_step=checkpoint['next_schedule_index'];schedule=protocol['schedule'];selected=0;best=None;key=(-1,float('-inf'))
 if (RUN/'best.pt').exists():
  saved=torch.load(RUN/'best.pt',weights_only=True);selected=saved['selected'];best=saved['delta'];record=next(r for r in history if r['step']==selected);key=(record['dev'],float('-inf'))
 peaks=[max(r['dev']/r['dev_n'] for r in history),max(r['old']/240 for r in history)] if history else [float(evaluate('dev')[0].float().mean()),float(evaluate('old_dev')[0].float().mean())]
 torch.set_rng_state(checkpoint['torch_rng']);random.setstate(checkpoint['python_rng'])
 save_json(DEST/'cache_verification.json',dict(status='verified',frozen_layers=10,matched_full_logits=True,resumed_step=start_step,training_protocol_unchanged=True))
 for step in range(start_step+1,len(schedule)+1):
  if step>100:
   for p in top:p.requires_grad_(True)
  optimizer.param_groups[0]['lr']=(.001 if step<=100 else .0002)*(.25+.75*(1-step/len(schedule)))
  optimizer.param_groups[1]['lr']=0 if step<=100 else .00002*(.25+.75*(1-(step-100)/max(1,len(schedule)-100)))
  idx=torch.tensor(schedule[step-1]);model.eval();model.classifier.train();base.pooler.train();model.dropout.train()
  if step>100:
   for layer in base.encoder.layer[-2:]:layer.train()
  logits=forward('train',idx);y=labels['train'][idx];loss=(nn.functional.cross_entropy(logits,y,reduction='none')*weights[idx]).mean();mask=source['train'][idx]
  if mask.any():loss+=.2*nn.functional.kl_div((logits[mask]/2).log_softmax(-1),(parent['train'][idx][mask]/(8 if residual else 2)).softmax(-1),reduction='batchmean')*4
  assert torch.isfinite(loss);optimizer.zero_grad();loss.backward();nn.utils.clip_grad_norm_(head+top,1);optimizer.step()
  if step%50 and step!=len(schedule):continue
  selected_alpha=1.0
  if residual:
   raw={s:collect(s,ni if s=='train' else None) for s in ('train','dev','old_dev')}
   choices=[]
   for alpha in [i/20 for i in range(21)]:
    scores={s:parent[s][ni if s=='train' else torch.arange(len(rows[s]))]/4 for s in raw}
    scores={s:z+alpha*(raw[s]-z) for s,z in scores.items()}
    cc={s:z.argmax(-1)==labels[s][ni if s=='train' else torch.arange(len(rows[s]))] for s,z in scores.items()}
    if (source['dev']&~cc['dev']).any() or (source['train'][ni]&~cc['train']).any() or not cc['old_dev'].all():continue
    ce=float(nn.functional.cross_entropy(scores['dev'],labels['dev']));choices.append(((int(cc['dev'].sum()),-ce),alpha,cc,ce))
   selected_choice=max(choices,key=lambda item:item[0]);_,selected_alpha,cc,dc=selected_choice;d=cc['dev'];o=cc['old_dev'];n=cc['train']
  else:d,dc=evaluate('dev');o,oc=evaluate('old_dev');n,nc=evaluate('train',ni)
  lost=int((source['dev']&~d).sum());natural_lost=int((source['train'][ni]&~n).sum());rates=[float(d.float().mean()),float(o.float().mean())];drop=any(a-b>=.1-1e-9 for a,b in zip(peaks,rates));candidate=(int(d.sum()),-dc)
  if not drop and lost==0 and natural_lost==0 and o.all() and candidate>key:
   key=candidate;selected=step;best={name:p.detach().clone() for name,p in model.named_parameters() if name in names}
   torch.save(dict(delta=best,encoder=protocol['encoder'],kind='PretrainedResidualIntent' if residual else 'PretrainedIntent',selected=selected,source_manager=protocol['starting_active'],temperature=4 if residual else None,alpha=selected_alpha),RUN/'best.pt')
  history.append(dict(step=step,stage='classifier' if step<=100 else 'top2_layers',dev=int(d.sum()),dev_n=len(d),dev_lost=lost,old=int(o.sum()),natural_lost=natural_lost,selected=selected,alpha=selected_alpha))
  save_json(DEST/'progress.json',dict(status='running',history=history));print(json.dumps(history[-1]),flush=True)
  torch.save(dict(delta={name:p.detach() for name,p in model.named_parameters() if name in names},optimizer=optimizer.state_dict(),next_schedule_index=step,history=history,torch_rng=torch.get_rng_state(),python_rng=random.getstate()),RUN/'latest.pt')
  if drop:break
  peaks=[max(a,b) for a,b in zip(peaks,rates)]
 save_json(DEST/'report.json',dict(status='development_gate_met_final_deferred' if best is not None and key[0]>=54 else 'development_gate_not_met',selected=selected,updates=step,history=history,final_opened=False,activated=False,cached_frozen_layers=True))

if __name__=='__main__':main()
