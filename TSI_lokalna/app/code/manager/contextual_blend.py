"""Select residual strength on disclosed DEV; never open locked final."""
from contextual_study import VectorReadout
from full_coverage import *

RUN=HERE/'contextual_blend_artifacts';DEST=OUT/'contextual_blend'

def main():
 torch.set_num_threads(1);torch.manual_seed(15102060)
 if RUN.exists():raise RuntimeError('Existing study')
 RUN.mkdir();DEST.mkdir(parents=True)
 protocol=json.loads((HERE/'polish_contextual_artifacts/protocol.json').read_text(encoding='utf-8'))
 tables=torch.load(HERE/'polish_contextual_artifacts/features.pt',weights_only=True)
 train=protocol['train'];t=tables['train'];mean=t['x'].mean(0);std=t['x'].std(0).clamp_min(.01)
 natural=torch.tensor([r['weight']>1 for r in train]);weights=torch.tensor([r['weight'] for r in train])
 masks={s:v['parent'].argmax(-1)==v['y'] for s,v in tables.items()}
 rng=random.Random(15102060);groups=[[i for i,r in enumerate(train) if r['label']==y] for y in range(5)]
 batches=[sum([rng.choices(g,k=20) for g in groups],[]) for _ in range(1000)]
 save_json(RUN/'protocol.json',dict(source='polish_contextual_artifacts',seed=15102060,steps=1000,alphas=[i/20 for i in range(21)],selection='DEV correct then CE subject to no parent-correct DEV/natural TRAIN/old DEV losses. Final80 remains closed.',train=train,dev=protocol['dev'],encoder=protocol['encoder']))
 best_key=(51,float('-inf'));history=[];selected=None
 for temperature in (1,4):
  model=VectorReadout(mean,std,temperature);optimizer=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=.03)
  peak=0
  for step,indices in enumerate(batches,1):
   idx=torch.tensor(indices);model.train();logits=model(t['x'][idx],t['parent'][idx]);y=t['y'][idx]
   loss=(nn.functional.cross_entropy(logits,y,reduction='none')*weights[idx]).mean()
   keep=masks['train'][idx]&natural[idx]
   if keep.any():
    right=logits[keep].gather(1,y[keep,None]).squeeze(1)
    wrong=logits[keep].masked_fill(nn.functional.one_hot(y[keep],5).bool(),-1e9).max(-1).values
    loss+=2*nn.functional.relu(1+wrong-right).mean()
   optimizer.zero_grad();loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1);optimizer.step()
   if step%50:continue
   model.eval()
   with torch.no_grad():raw={s:model(v['x'],v['parent']) for s,v in tables.items()}
   local=None
   for alpha in [i/20 for i in range(21)]:
    mixed={s:(1-alpha)*v['parent']/temperature+alpha*raw[s] for s,v in tables.items()}
    good={s:z.argmax(-1)==tables[s]['y'] for s,z in mixed.items()}
    losses={s:int((masks[s]&~g&(natural if s=='train' else torch.ones_like(g))).sum()) for s,g in good.items()}
    key=(int(good['dev'].sum()),-float(nn.functional.cross_entropy(mixed['dev'],tables['dev']['y'])))
    if any(losses.values()):continue
    if local is None or key>local[0]:local=(key,alpha)
    if key>best_key:
     best_key=key;selected=dict(step=step,temperature=temperature,alpha=alpha,dev=key[0])
     torch.save(dict(kind='ContextualBlend',weights=copy.deepcopy(model.state_dict()),temperature=temperature,alpha=alpha,encoder=protocol['encoder'],source_manager=protocol['starting_active'],selection=selected),RUN/'best.pt')
   rate=int((raw['dev'].argmax(-1)==tables['dev']['y']).sum());drop=peak-rate>=6;peak=max(peak,rate)
   history.append(dict(step=step,temperature=temperature,raw_dev=rate,eligible_best=local,selected=selected))
   save_json(DEST/'progress.json',dict(status='running',history=history));print(json.dumps(history[-1]),flush=True)
   if drop:break
 save_json(DEST/'report.json',dict(status='development_gate_met_final_deferred' if best_key[0]>=54 else 'development_gate_not_met',selected=selected,dev_correct=best_key[0],dev_n=60,history=history,final_opened=False,activated=False))

if __name__=='__main__':main()
