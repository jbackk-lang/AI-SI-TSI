from pathlib import Path
import torch,random,json,hashlib
from torch.nn import functional as F
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1);store=ROOT/'artifacts/binary_argument_repair';store.mkdir(exist_ok=True)
if (store/'schedule.pt').exists():raise RuntimeError('Run exists; inspect before resume')

sourcepath=ROOT/'artifacts/best/word_context_vocabulary_2100.pt';source=torch.load(sourcepath,weights_only=True);data=torch.load(ROOT/'artifacts/binary_argument_name_training/rows.pt',weights_only=True);r=random.Random(318927654);pair_groups={}
for row in data['rows']:pair_groups.setdefault(row['pair_id'].rsplit('_',1)[0],set()).add(row['pair_id'])
held=set()
for keys in pair_groups.values():
 keys=sorted(keys);r.shuffle(keys);held.update(keys[:len(keys)//5])
train=[x for x in data['rows'] if x['pair_id'] not in held];hard=[x for x,c in zip(data['rows'],data['correct_masks'][2]) if not bool(c) and x['pair_id'] not in held];assert hard
replay=torch.load(ROOT/'artifacts/composition_retention_mining/rows.pt',weights_only=True)['rows']+torch.load(ROOT/'artifacts/footer_contrast_training/rows.pt',weights_only=True)['rows'];replay+=[x for x in torch.load(ROOT/'artifacts/parser_quality/rows.pt',weights_only=True)['rows'] if x.get('group')=='quality_train_valid_same_args']
schedule=[[hard[r.randrange(len(hard))] for j in range(7)]+[train[r.randrange(len(train))] for j in range(28)]+[replay[r.randrange(len(replay))] for j in range(35)] for k in range(50)]
torch.save({'batches':schedule,'held_pair_ids':sorted(held),'rows':data['rows'],'hard_training_rows':len(hard),'scope':'Same50x70TRAINrows both;20%NAMEPAIRheldstratifiedop/family; rareTRAINerrorsoversampled7of70'},store/'schedule.pt')
names=set(x['text'][x['spans'][h]:x['spans'][h+1]+1] for x in train+replay for h in [0,2]);(store/'training_names_seen.json').write_text(json.dumps(sorted(names)),encoding='utf-8')
teacher=TSISystem(sourcepath).language
for p in teacher.parameters():p.requires_grad_(False)
def targets(batch,tokens):
 result=[]
 for row,t in zip(batch,tokens):result.append([next(i for i,(w,a,b) in enumerate(t) if a==row['spans'][h] and b==row['spans'][h+1]+1) for h in [0,2]])
 return torch.tensor(result)
report={'scope':'Arguments-only TRAIN50steps; freshAdamWBOTH, sourceoldoptimizer archived; no TEST gold','arms':{}}
for arm,path in [('control',sourcepath),('features',sourcepath)]:
 model=TSISystem(path).language
 for p in model.parameters():p.requires_grad_(False)
 for p in model.arguments.parameters():p.requires_grad_(True)
 if arm=='features':
  for n,p in model.named_parameters():
   if n.startswith('lexical_'):p.requires_grad_(True)
 params=[p for p in model.parameters() if p.requires_grad];frozen={k:v.clone() for k,v in model.state_dict().items() if k not in dict(model.named_parameters()) or not dict(model.named_parameters())[k].requires_grad};optimizer=torch.optim.AdamW(params,lr=.0003);torch.set_rng_state(source['torch_rng']);target=store/arm;target.mkdir(exist_ok=True);checks=[]
 for k,batch in enumerate(schedule,1):
  o,p,t=model([x['text'] for x in batch]);gold=targets(batch,t);ops=torch.tensor([x['operator'] for x in batch]);mask=torch.ones_like(gold,dtype=torch.bool);mask[(ops==0)|(ops==6),1]=False;flat=mask.reshape(-1);loss=F.cross_entropy(p.reshape(-1,p.shape[-1])[flat],gold.reshape(-1)[flat])
  with torch.no_grad():to,tp,tt=teacher([x['text'] for x in batch]);correct=((tp.argmax(-1)==gold)|~mask).all(-1);chosen=(mask&correct.unsqueeze(-1)).reshape(-1)
  if chosen.any():loss+=.2*F.kl_div(p.reshape(-1,p.shape[-1])[chosen].log_softmax(-1),tp.reshape(-1,tp.shape[-1])[chosen].softmax(-1),reduction='batchmean')
  optimizer.zero_grad();loss.backward();assert torch.isfinite(loss) and all(z.grad is None or torch.isfinite(z.grad).all() for z in params);torch.nn.utils.clip_grad_norm_(params,1);optimizer.step();assert all(torch.isfinite(z).all() for z in params);assert all(torch.equal(v,model.state_dict()[key]) for key,v in frozen.items())
  state={'weights':model.trainable_state(),'optimizer':optimizer.state_dict(),'model_kind':'word_lexical_attention','base_path':source['base_path'],'base_sha':source['base_sha'],'source':str(sourcepath),'source_sha':hashlib.sha256(sourcepath.read_bytes()).hexdigest(),'step':k,'rng':r.getstate(),'torch_rng':torch.get_rng_state(),'last_batch':batch,'schedule_file':str(store/'schedule.pt'),'next_batch_index':k,'trainable_names':[n for n,z in model.named_parameters() if z.requires_grad],'optimizer_initialization':'fresh_BOTH_argument_list_changed','frozen_source_unchanged':True};tmp=target/f'step_{k}.tmp';torch.save(state,tmp);tmp.replace(target/f'step_{k}.pt')
  if k%25==0:checks.append({'step':k,'loss':float(loss.detach())});print(arm,checks[-1],flush=True)
 report['arms'][arm]={'trainable_parameters':sum(z.numel() for z in params),'checks':checks,'frozen_source_unchanged':True};(ROOT.parents[1]/'outputs/TSI_ARGUMENTY_NAPRAWA_NAZWY_NAUKA.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
