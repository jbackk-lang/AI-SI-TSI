from pathlib import Path
import torch,json,random
from torch.nn import functional as F
from system import TSISystem
from word_lexical_scaled import WordLexicalScaled
ROOT=Path(__file__).parent;torch.set_num_threads(1);store=ROOT/'artifacts/lexical_feature_scale';store.mkdir(exist_ok=True)
if list(store.glob('step_*.pt')):raise RuntimeError('Already started; inspect before duplicate')
source_path=ROOT/'artifacts/best/word_lexical_1950.pt';source=torch.load(source_path,weights_only=True,map_location='cpu');teacher=TSISystem(source_path).language;model=WordLexicalScaled(teacher.memory);model.load_source(source['weights'])
for p in teacher.parameters():p.requires_grad_(False)
for n,p in model.named_parameters():p.requires_grad_(n=='log_feature_scale')
snapshot={k:v.clone() for k,v in model.state_dict().items() if k!='log_feature_scale'};rows=[]
for step in range(1901,1951):rows.extend(torch.load(ROOT/f'artifacts/word_lexical_comparison/lexical/step_{step}.pt',weights_only=True,map_location='cpu')['last_batch'])
torch.save({'rows':rows},store/'training_rows.pt');names=set()
for row in rows:names.update(row['text'][row['spans'][h]:row['spans'][h+1]+1] for h in [0,2])
(store/'training_names_seen.json').write_text(json.dumps(sorted(names)),encoding='utf-8')
optimizer=torch.optim.AdamW([model.log_feature_scale],lr=.02,weight_decay=0);r=random.Random();r.setstate(source['rng']);torch.set_rng_state(source['torch_rng']);checks=[]
for step in range(1,31):
 batch=[rows[r.randrange(len(rows))] for _ in range(64)];o,p,t=model([x['text'] for x in batch]);gold=torch.tensor([x['operator'] for x in batch]);args=[]
 for x,tokens in zip(batch,t):args.append([next(i for i,(_,a,b) in enumerate(tokens) if a==x['spans'][2*h] and b==x['spans'][2*h+1]+1) for h in range(2)])
 args=torch.tensor(args);mask=torch.ones_like(args,dtype=torch.bool);mask[(gold==0)|(gold==6),1]=False
 loss=F.cross_entropy(o,gold)+F.cross_entropy(p.reshape(-1,p.shape[-1])[mask.reshape(-1)],args.reshape(-1)[mask.reshape(-1)])
 with torch.no_grad():to,tp,_=teacher([x['text'] for x in batch]);ok=(to.argmax(-1)==gold)&((tp.argmax(-1)==args)|~mask).all(-1)
 if ok.any():
  loss+=.2*F.kl_div(o[ok].log_softmax(-1),to[ok].softmax(-1),reduction='batchmean');ids=(mask&ok.unsqueeze(-1)).reshape(-1);loss+=.2*F.kl_div(p.reshape(-1,p.shape[-1])[ids].log_softmax(-1),tp.reshape(-1,tp.shape[-1])[ids].softmax(-1),reduction='batchmean')
 optimizer.zero_grad();loss.backward();assert torch.isfinite(loss) and torch.isfinite(model.log_feature_scale.grad);optimizer.step();assert torch.isfinite(model.log_feature_scale)
 path=store/f'step_{step}.pt';tmp=path.with_suffix('.tmp');torch.save({'weights':model.trainable_state(),'optimizer':optimizer.state_dict(),'rng':r.getstate(),'torch_rng':torch.get_rng_state(),'step':step,'model_kind':'word_lexical_scaled','base_sha':source['base_sha'],'base_path':source['base_path'],'source':str(source_path),'last_batch':batch,'trainable_parameters':1},tmp);tmp.replace(path)
 if step%10==0:checks.append({'step':step,'scale':float(model.log_feature_scale.detach().exp()),'loss':float(loss.detach())});print(checks[-1],flush=True)
assert all(torch.equal(v,model.state_dict()[k]) for k,v in snapshot.items())
report={'scope':'ONE scalar learned on TRAINING rows only; all prior weights bitwise unchanged, no test-selected scale','checks':checks,'source_bitwise_unchanged':True,'state':'completed_requires_new_validation'}
(ROOT.parents[1]/'outputs/TSI_CECHY_SILA_NAUKA.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
