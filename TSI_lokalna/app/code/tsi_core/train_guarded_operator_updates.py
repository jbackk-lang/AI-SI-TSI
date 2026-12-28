from pathlib import Path
import json,torch,random,hashlib
from torch.nn import functional as F
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1);store=ROOT/'artifacts/operator_guarded_updates';store.mkdir(exist_ok=True)
if (store/'schedule.pt').exists():raise RuntimeError('Run exists; inspect before resume')
sourcepath=ROOT/'artifacts/best/word_operator_control_50.pt';source_sha=hashlib.sha256(sourcepath.read_bytes()).hexdigest();cp=torch.load(sourcepath,weights_only=True);model=TSISystem(sourcepath).language
for z in model.parameters():z.requires_grad_(False)
for z in model.operator.parameters():z.requires_grad_(True)
clean=torch.load(ROOT/'artifacts/context_components_clean_training/rows.pt',weights_only=True)['rows'];r=random.Random(419283765);held=set()
for op in range(7):
 ids=sorted(set(x['pair_id'] for x in clean if x['operator']==op));r.shuffle(ids);held.update(ids[:len(ids)//5])
rows=clean+torch.load(ROOT/'artifacts/footer_contrast_training/rows.pt',weights_only=True)['rows'];training=torch.tensor([x.get('pair_id') not in held for x in rows]);xs=[];ds=[];argok=[];gold=torch.tensor([x['operator'] for x in rows])
capture=[];hook=model.operator.register_forward_pre_hook(lambda m,a:capture.append(a[0].detach()))
for start in range(0,len(rows),64):
 batch=rows[start:start+64]
 with torch.no_grad():o,p,t=model([x['text'] for x in batch]);xs.append(capture.pop());ds.append((o-model.context_states['native_operator']).detach())
 for j,row in enumerate(batch):
  count=1 if row['operator'] in [0,6] else 2;expected=[row['text'][row['spans'][h]:row['spans'][h+1]+1] for h in [0,2]][:count];actual=[t[j][int(i)][0] for i in p[j].argmax(-1)[:count]];argok.append(actual==expected)
hook.remove();x=torch.cat(xs);delta=torch.cat(ds)
with torch.no_grad():baseline=model.operator(x)+delta;correct=baseline.argmax(-1)==gold
protected=training&correct&torch.tensor(argok);wrong=training&~correct;assert wrong.any() and protected.any();classes=[torch.where(wrong)[0],torch.where(training&correct)[0]];torch.manual_seed(419283765);schedule=[torch.cat([z[torch.randint(len(z),(64,))] for z in classes]) for _ in range(25)]
torch.save({'rows':rows,'features':x,'fixed_delta':delta,'gold':gold,'training_mask':training,'protected_mask':protected,'source_logits':baseline,'held_pair_ids':sorted(held),'batch_ids':schedule,'scope':'FROZENNNfeature cache TRAIN only; held namepairs excluded from guard and gradients'},store/'schedule.pt')
(store/'training_names_seen.json').write_text(json.dumps(sorted(set(v['text'][v['spans'][h]:v['spans'][h+1]+1] for v,m in zip(rows,training) if m for h in [0,2]))),encoding='utf-8');original={k:v.clone() for k,v in model.operator.state_dict().items()};report={'scope':'25matchedupdates nativeoperator903 ONLY; freshSGDBOTH; guarded accepts only zero protectedTRAINop regressions. No guarantee TEST preservation','held_rows':int((~training).sum()),'protected_training_rows':int(protected.sum()),'arms':{}}
for arm in ['plain','guarded']:
 model.operator.load_state_dict(original);optimizer=torch.optim.SGD(model.operator.parameters(),lr=.01);torch.set_rng_state(cp['torch_rng']);target=store/arm;target.mkdir(exist_ok=True);checks=[];accepted=0
 for step,ids in enumerate(schedule,1):
  logits=model.operator(x[ids])+delta[ids];loss=F.cross_entropy(logits,gold[ids]);keep=correct[ids]
  if keep.any():loss+=.2*F.kl_div(logits[keep].log_softmax(-1),baseline[ids][keep].softmax(-1),reduction='batchmean')
  optimizer.zero_grad();loss.backward();assert torch.isfinite(loss) and all(z.grad is None or torch.isfinite(z.grad).all() for z in model.operator.parameters());prior={k:v.clone() for k,v in model.operator.state_dict().items()};lr=.01;ok=False;backtracks=0
  for attempt in range(7 if arm=='guarded' else 1):
   model.operator.load_state_dict(prior);optimizer.param_groups[0]['lr']=lr;optimizer.step()
   with torch.no_grad():protected_losses=int(((model.operator(x[protected])+delta[protected]).argmax(-1)!=gold[protected]).sum())
   if arm=='plain' or protected_losses==0:ok=True;break
   backtracks+=1;lr*=.5
  if not ok:model.operator.load_state_dict(prior)
  accepted+=int(ok);assert all(torch.isfinite(z).all() for z in model.operator.parameters())
  with torch.no_grad():all_logits=model.operator(x)+delta;pred=all_logits.argmax(-1);entry={'step':step,'accepted':ok,'lr':lr if ok else 0,'backtracks':backtracks,'protected_lost':int(((pred!=gold)&protected).sum()),'training_operator_correct':int(((pred==gold)&training).sum()),'held_operator_correct':int(((pred==gold)&~training).sum())}
  state={'weights':model.trainable_state(),'optimizer':optimizer.state_dict(),'model_kind':'word_lexical_attention','base_path':cp['base_path'],'base_sha':cp['base_sha'],'source':str(sourcepath),'source_sha':source_sha,'step':step,'rng':r.getstate(),'torch_rng':torch.get_rng_state(),'schedule_file':str(store/'schedule.pt'),'next_batch_index':step,'batch_ids':ids,'acceptance':entry,'trainable_names':['operator.weight','operator.bias'],'optimizer_initialization':'fresh_SGD_BOTH_source_old_optimizer_archived'}
  tmp=target/f'step_{step}.tmp';torch.save(state,tmp);tmp.replace(target/f'step_{step}.pt');checks.append(entry)
 report['arms'][arm]={'checks':checks,'accepted_steps':accepted};(ROOT.parents[1]/'outputs/TSI_OPERATORY_AKTUALIZACJE_Z_OGRANICZENIEM.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(arm,checks[-1],flush=True)
assert hashlib.sha256(sourcepath.read_bytes()).hexdigest()==source_sha
