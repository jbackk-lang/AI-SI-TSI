from pathlib import Path
import torch,random,json,hashlib
from torch.nn import functional as F
from language_selector import LanguageSelector
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/lexical_selector';STORE.mkdir(exist_ok=True)
if list(STORE.glob('step_*.pt')):raise RuntimeError('Existing selector run; inspect before resume')
torch.set_num_threads(1);torch.manual_seed(651928);r=random.Random(831925)
paths=[ROOT/'artifacts/word_frame_curriculum/balanced_frames/step_1900.pt',ROOT/'artifacts/word_lexical_comparison/lexical/step_1950.pt'];model=LanguageSelector(paths)
rows=[]
for directory in ['word_frame_curriculum/balanced_frames','word_lexical_comparison/lexical']:
 files=sorted((ROOT/'artifacts'/directory).glob('step_*.pt'),key=lambda p:int(p.stem.split('_')[-1]));selected=r.sample(files,10)
 for path in selected:rows.extend(torch.load(path,weights_only=True,map_location='cpu')['last_batch'])
pool=torch.load(ROOT/'artifacts/word_language_stabilization/frozen_pool.pt',weights_only=True)['batches']
for batch in r.sample(pool,20):rows.extend(batch)
torch.save(dict(rows=rows),STORE/'training_rows.pt');names=set()
for row in rows:names.update(row['text'][row['spans'][j]:row['spans'][j+1]+1] for j in [0,2])
(STORE/'training_names_seen.json').write_text(json.dumps(sorted(names),ensure_ascii=False),encoding='utf-8')
features=[];targets=[];usable=[];oracle=0
for begin in range(0,len(rows),64):
 batch=rows[begin:begin+64];x,outputs=model.features([row['text'] for row in batch]);features.append(x);correct=[]
 for o,p,t in outputs:
  pred_op=o.argmax(-1);pred_arg=p.argmax(-1);flags=[]
  for i,row in enumerate(batch):
   count=1 if row['operator'] in [0,6] else 2;expected=[row['text'][row['spans'][j]:row['spans'][j+1]+1] for j in [0,2]][:count];actual=[t[i][int(k)][0] for k in pred_arg[i,:count]];flags.append(int(pred_op[i])==row['operator'] and actual==expected)
  correct.append(torch.tensor(flags))
 mask=correct[0]^correct[1];labels=(~correct[0]&correct[1]).long();targets.append(labels);usable.append(mask);oracle+=int(mask.sum())
 print('cached',min(begin+64,len(rows)),flush=True) if begin%1024==0 else None
x=torch.cat(features);gold=torch.cat(targets);mask=torch.cat(usable);torch.save(dict(features=x,targets=gold,usable=mask),STORE/'training_features.pt');optimizer=torch.optim.AdamW(model.gate.parameters(),lr=.001);report=dict(state='running',parameters=sum(p.numel() for p in model.gate.parameters()),training_rows=len(rows),oracle_parse_correct=oracle,expert_paths=list(map(str,paths)),checks=[],scope='Train gate only on exclusive-correct TRAINING parses, balanced sampling; both-correct and both-wrong excluded; cannot repair both-wrong; no test gold')
classes=[torch.where(mask&(gold==j))[0] for j in range(2)]
report['exclusive_correct_counts']=[len(z) for z in classes]
(ROOT.parents[1]/'outputs/TSI_CECHY_SELEKTOR_NAUKA.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
if min(map(len,classes))<8:
 report['state']='insufficient_training_complementarity_no_gate_training'
 (ROOT.parents[1]/'outputs/TSI_CECHY_SELEKTOR_NAUKA.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
 raise SystemExit(0)
for step in range(1,101):
 ids=torch.cat([z[torch.randint(0,len(z),(64,))] for z in classes]);keep=mask[ids];logits=model.gate(x[ids]);loss=F.cross_entropy(logits[keep],gold[ids][keep]);optimizer.zero_grad();assert torch.isfinite(loss);loss.backward();assert all(torch.isfinite(p.grad).all() for p in model.gate.parameters());optimizer.step();assert all(torch.isfinite(p).all() for p in model.gate.parameters())
 path=STORE/f'step_{step}.pt';tmp=path.with_suffix('.tmp');torch.save(dict(weights=model.gate.state_dict(),optimizer=optimizer.state_dict(),step=step,model_kind='language_selector',expert_paths=list(map(str,paths)),expert_shas=[hashlib.sha256(p.read_bytes()).hexdigest() for p in paths],rng=r.getstate(),torch_rng=torch.get_rng_state()),tmp);tmp.replace(path)
 if step%50==0:
  with torch.no_grad():pred=model.gate(x).argmax(-1);accuracy=int((pred[mask]==gold[mask]).sum())
  report['checks'].append(dict(step=step,loss=float(loss.detach()),training_selection_correct=accuracy,eligible=int(mask.sum())));(ROOT.parents[1]/'outputs/TSI_CECHY_SELEKTOR_NAUKA.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(report['checks'][-1],flush=True)
report['state']='completed_requires_independent_validation';(ROOT.parents[1]/'outputs/TSI_CECHY_SELEKTOR_NAUKA.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
