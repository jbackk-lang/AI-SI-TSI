"""Select task-adapted correction over the deployed ensemble, DEV only."""
import polish_semantics
from transformer_intent import build_model
from full_coverage import *

RUN=HERE/'composite_selection_artifacts';DEST=OUT/'composite_selection'

def main():
 torch.set_num_threads(2)
 if RUN.exists():raise RuntimeError('Existing composite selection')
 RUN.mkdir();DEST.mkdir(parents=True)
 protocol=json.loads((HERE/'polish_residual_artifacts/protocol.json').read_text(encoding='utf-8'))
 original=json.loads((HERE/'polish_contextual_artifacts/protocol.json').read_text(encoding='utf-8'))
 assert protocol['train']==original['train'] and protocol['dev']==original['dev'],'Cached row order mismatch'
 current=json.loads((HERE/'active_manager.json').read_text(encoding='utf-8'));assert current['model_kind']=='learned_ensemble'
 assert current==json.loads((OUT/'ensemble_selection/active_manifest.json').read_text(encoding='utf-8'))
 ensemble=torch.load(current['checkpoint'],weights_only=True)
 table=torch.load(HERE/'ensemble_selection_artifacts/logits.pt',weights_only=True)
 teacher={s:table['base'][s]+ensemble['alpha']*table['residual'][s]+ensemble['beta']*table['other'][s] for s in table['base']}
 rows={s:protocol[s] for s in ('train','dev')};rows['old_dev']=json.loads((ART/'fixtures.json').read_text(encoding='utf-8'))['dev']
 labels={s:torch.tensor([r['label'] for r in rr]) for s,rr in rows.items()}
 natural=torch.tensor([r['weight']>1 for r in rows['train']]);indices={s:(natural.nonzero().flatten() if s=='train' else torch.arange(len(rr))) for s,rr in rows.items()}
 masks={s:teacher[s][idx].argmax(-1)==labels[s][idx] for s,idx in indices.items()}
 cache=torch.load(HERE/'polish_intent_artifacts/lower10_cache.pt',weights_only=True)
 checkpoint_path=HERE/'polish_residual_artifacts/best.pt';checkpoint=torch.load(checkpoint_path,weights_only=True)
 tokenizer,model,names=build_model(checkpoint['encoder']);model.load_state_dict(checkpoint['delta'],strict=False);model.eval();base=model.base_model
 raw={}
 with torch.no_grad():
  for s,rr in rows.items():
   encoded=tokenizer([r['text'] for r in rr],padding=True,truncation=True,max_length=192,return_tensors='pt');parts=[]
   for start in range(0,len(indices[s]),32):
    idx=indices[s][start:start+32];mask=encoded['attention_mask'][idx];limit=int(mask.sum(-1).max());hidden=cache[s][idx,:limit];mask=mask[:,:limit]
    extended=base.get_extended_attention_mask(mask,mask.shape)
    for layer in base.encoder.layer[-2:]:hidden=layer(hidden,attention_mask=extended)[0]
    parts.append(model.classifier(model.dropout(base.pooler(hidden))))
   raw[s]=torch.cat(parts)
 best=None;history=[]
 for gamma in [i/20 for i in range(21)]:
  logits={s:teacher[s][idx]+gamma*raw[s] for s,idx in indices.items()}
  good={s:z.argmax(-1)==labels[s][indices[s]] for s,z in logits.items()}
  lost={s:int((masks[s]&~good[s]).sum()) for s in good};correct=int(good['dev'].sum());ce=float(nn.functional.cross_entropy(logits['dev'],labels['dev']))
  history.append(dict(gamma=gamma,dev=correct,lost=lost,ce=ce))
  if any(lost.values()):continue
  key=(correct,-ce)
  if best is None or key>best[0]:best=(key,gamma)
 key,gamma=best
 save_json(RUN/'protocol.json',dict(train=protocol['train'],dev=protocol['dev'],final=protocol['final'],starting_active=current,selection='Fixed current ensemble plus gamma*learned native task correction, gamma0..1 step.05. DEV correct then CE with zero current-correct DEV/natural TRAIN/old DEV losses. No final80 predictions used.',native_selected=checkpoint['selected'],encoder=checkpoint['encoder']))
 torch.save(dict(kind='CompositeResidualIntent',source_manager=current,native=checkpoint,gamma=gamma),RUN/'best.pt')
 save_json(DEST/'selection.json',dict(status='completed',selected=checkpoint['selected'],dev_before=int(masks['dev'].sum()),dev_after=key[0],gamma=gamma,history=history,final_evaluated=False))
 print(json.dumps(dict(before=int(masks['dev'].sum()),after=key[0],gamma=gamma)),flush=True)

if __name__=='__main__':main()
