from pathlib import Path
import torch,json,random,hashlib
from torch.nn import functional as F
from parser_quality import ParserQuality
ROOT=Path(__file__).parent;torch.set_num_threads(1);store=ROOT/'artifacts/parser_quality_data_comparison';store.mkdir(exist_ok=True)
if (store/'schedule.pt').exists():raise RuntimeError('Comparison exists; inspect before resume')
source=ROOT/'artifacts/parser_quality/context/step_100.pt';cp=torch.load(source,weights_only=True);old=torch.load(ROOT/'artifacts/parser_quality/schedule.pt',weights_only=True);new=torch.load(ROOT/'artifacts/parser_quality_diverse_training/rows.pt',weights_only=True)
r=random.Random(319827465);frames=sorted(set(x['frame_id'] for x in new['rows']));r.shuffle(frames);held=set(frames[:len(frames)//5]);nv=torch.tensor([x['frame_id'] in held for x in new['rows']]);ov=old['validation_mask'];x=torch.cat([old['context_features'],new['features']]);y=torch.cat([old['labels'],new['labels']]);val=torch.cat([ov,nv]);oldtrain=torch.cat([~ov,torch.zeros(len(nv),dtype=torch.bool)]);expanded=~val
# Same uniform random draws for balanced classes, deliberately different eligible rows.
torch.manual_seed(319827465);draws=torch.rand(100,2,64);schedules={}
for name,mask in [('control',oldtrain),('expanded',expanded)]:
 classes=[torch.where(mask&(y==j))[0] for j in [0,1]];assert min(map(len,classes))>0
 schedules[name]=[torch.cat([z[(draws[k,j]*len(z)).long()] for j,z in enumerate(classes)]) for k in range(100)]
for rows in [new['rows']]:assert not set(z['frame_id'] for z,m in zip(rows,nv) if not m)&held
torch.save({'features':x,'labels':y,'validation_mask':val,'batch_ids':schedules,'scope':'Same updates/class-balanced random draws; intentionally different training data; COMMON whole-frame training validation'},store/'schedule.pt')
report={'source':str(source),'optimizer':'Source AdamW state preserved BOTH; source RNG restored after construction','scope':'Only frozen parser quality judge; common training validation thresholds; not test performance','arms':{}}
for name in ['control','expanded']:
 model=ParserQuality.from_checkpoint(source);optimizer=torch.optim.AdamW(model.judge.parameters(),lr=.001);optimizer.load_state_dict(cp['optimizer']);torch.set_rng_state(cp['torch_rng']);target=store/name;target.mkdir(exist_ok=True);checks=[]
 for k,ids in enumerate(schedules[name],1):
  loss=F.cross_entropy(model.judge(x[ids]),y[ids]);optimizer.zero_grad();loss.backward();assert torch.isfinite(loss) and all(p.grad is None or torch.isfinite(p.grad).all() for p in model.judge.parameters());optimizer.step();assert all(torch.isfinite(p).all() for p in model.judge.parameters())
  state={'model_kind':'parser_quality','feature_mode':'context','weights':model.judge.state_dict(),'optimizer':optimizer.state_dict(),'parser_path':cp['parser_path'],'parser_sha':cp['parser_sha'],'step':100+k,'rng':r.getstate(),'torch_rng':torch.get_rng_state(),'schedule_file':str(store/'schedule.pt'),'next_batch_index':k,'source':str(source),'arm':name}
  tmp=target/f'step_{100+k}.tmp';torch.save(state,tmp);tmp.replace(target/f'step_{100+k}.pt')
  if k%50==0:checks.append({'step':100+k,'loss':float(loss.detach())});print(name,checks[-1],flush=True)
 with torch.no_grad():scores=model.judge(x[val]).softmax(-1)[:,1];gold=y[val]
 threshold=None;best=0;metrics=None
 for value in torch.unique(scores):
  a=scores>=value;n=int(a.sum());correct=int(gold[a].sum())
  if n>=100 and correct/n>=.99 and n>best:best=n;threshold=float(value);metrics={'accepted':n,'precision':correct/n,'coverage':n/len(gold),'false_acceptance':n-correct,'correct_rejected':int(gold.sum())-correct}
 state['threshold']=threshold;tmp=target/'calibrated.tmp';torch.save(state,tmp);tmp.replace(target/'calibrated.pt');report['arms'][name]={'checks':checks,'threshold_from_common_training_validation':threshold,'training_validation_metrics':metrics};(ROOT.parents[1]/'outputs/TSI_OCENA_JAKOSCI_DANE_POROWNANIE.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
 assert hashlib.sha256(Path(cp['parser_path']).read_bytes()).hexdigest()==cp['parser_sha']
print(json.dumps(report),flush=True)
