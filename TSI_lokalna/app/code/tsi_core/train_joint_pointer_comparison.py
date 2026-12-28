from pathlib import Path
import torch,random,json,hashlib
from torch.nn import functional as F
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1);store=ROOT/'artifacts/joint_pointer_comparison';store.mkdir(exist_ok=True)
if (store/'schedule.pt').exists():raise RuntimeError('Run exists; inspect before resume')
sourcepath=ROOT/'artifacts/best/word_composition_replay_2050.pt';initial=ROOT/'artifacts/joint_pointer_transfer/initial.pt';source=torch.load(sourcepath,weights_only=True);initialcp=torch.load(initial,weights_only=True);assert initialcp['source_sha']==hashlib.sha256(sourcepath.read_bytes()).hexdigest()
split=torch.load(ROOT/'artifacts/composition_replay_comparison/expanded_replay/split.pt',weights_only=True);held=set(split['held_frames']);mined=split['rows'];rows=[x for x in mined if x['frame_id'] not in held];rows+=torch.load(ROOT/'artifacts/footer_contrast_training/rows.pt',weights_only=True)['rows'];rows+=[x for x in torch.load(ROOT/'artifacts/parser_quality/rows.pt',weights_only=True)['rows'] if x.get('group')=='quality_train_valid_same_args'];r=random.Random(918273645);schedule=[[rows[r.randrange(len(rows))] for j in range(70)] for k in range(50)];torch.save({'batches':schedule,'rows':rows,'held_frames':sorted(held),'scope':'SAME50x70 TRAINbatches both; heldwholeframesexcluded'},store/'schedule.pt')
# Save complete names manifest for future blocked generators.
names=set(x['text'][x['spans'][h]:x['spans'][h+1]+1] for x in rows for h in [0,2]);(store/'training_names_seen.json').write_text(json.dumps(sorted(names)),encoding='utf-8')
teacher=TSISystem(sourcepath).language
for p in teacher.parameters():p.requires_grad_(False)
def targets(batch,tokens):
 result=[]
 for row,t in zip(batch,tokens):result.append([next(i for i,(w,a,b) in enumerate(t) if a==row['spans'][h] and b==row['spans'][h+1]+1) for h in [0,2]])
 return torch.tensor(result)
report={'scope':'Arguments-only TRAIN50steps; freshAdamWBOTH, sourceoldoptimizer archived; no TEST gold','arms':{}}
for arm,path in [('control',sourcepath),('joint',initial)]:
 model=TSISystem(path).language
 for p in model.parameters():p.requires_grad_(False)
 for p in model.arguments.parameters():p.requires_grad_(True)
 if arm=='joint':
  for p in model.joint_pointer.parameters():p.requires_grad_(True)
 params=[p for p in model.parameters() if p.requires_grad];frozen={k:v.clone() for k,v in model.state_dict().items() if k not in dict(model.named_parameters()) or not dict(model.named_parameters())[k].requires_grad};optimizer=torch.optim.AdamW(params,lr=.0003);torch.set_rng_state(source['torch_rng']);target=store/arm;target.mkdir(exist_ok=True);checks=[]
 for k,batch in enumerate(schedule,1):
  o,p,t=model([x['text'] for x in batch]);gold=targets(batch,t);ops=torch.tensor([x['operator'] for x in batch]);mask=torch.ones_like(gold,dtype=torch.bool);mask[(ops==0)|(ops==6),1]=False;flat=mask.reshape(-1);loss=F.cross_entropy(p.reshape(-1,p.shape[-1])[flat],gold.reshape(-1)[flat])
  with torch.no_grad():to,tp,tt=teacher([x['text'] for x in batch]);correct=((tp.argmax(-1)==gold)|~mask).all(-1);chosen=(mask&correct.unsqueeze(-1)).reshape(-1)
  if chosen.any():loss+=.2*F.kl_div(p.reshape(-1,p.shape[-1])[chosen].log_softmax(-1),tp.reshape(-1,tp.shape[-1])[chosen].softmax(-1),reduction='batchmean')
  optimizer.zero_grad();loss.backward();assert torch.isfinite(loss) and all(z.grad is None or torch.isfinite(z.grad).all() for z in params);torch.nn.utils.clip_grad_norm_(params,1);optimizer.step();assert all(torch.isfinite(z).all() for z in params);assert all(torch.equal(v,model.state_dict()[key]) for key,v in frozen.items())
  state={'weights':model.trainable_state(),'optimizer':optimizer.state_dict(),'model_kind':'word_joint_pointer' if arm=='joint' else 'word_lexical_attention','base_path':source['base_path'],'base_sha':source['base_sha'],'source':str(sourcepath),'source_sha':hashlib.sha256(sourcepath.read_bytes()).hexdigest(),'step':k,'rng':r.getstate(),'torch_rng':torch.get_rng_state(),'last_batch':batch,'schedule_file':str(store/'schedule.pt'),'next_batch_index':k,'trainable_names':[n for n,z in model.named_parameters() if z.requires_grad],'optimizer_initialization':'fresh_BOTH_argument_list_changed','frozen_source_unchanged':True};tmp=target/f'step_{k}.tmp';torch.save(state,tmp);tmp.replace(target/f'step_{k}.pt')
  if k%25==0:checks.append({'step':k,'loss':float(loss.detach())});print(arm,checks[-1],flush=True)
 report['arms'][arm]={'trainable_parameters':sum(z.numel() for z in params),'checks':checks,'frozen_source_unchanged':True};(ROOT.parents[1]/'outputs/TSI_ARGUMENTY_WSPOLNY_ODCZYT_NAUKA.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
