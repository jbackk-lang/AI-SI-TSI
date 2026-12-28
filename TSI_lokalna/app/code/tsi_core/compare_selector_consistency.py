from pathlib import Path
import torch,json,hashlib,random
from torch.nn import functional as F
from language_selector import LanguageSelector
from language_consistency_selector import LanguageConsistencySelector
ROOT=Path(__file__).parent;torch.set_num_threads(1)
store=ROOT/'artifacts/selector_consistency_comparison';store.mkdir(exist_ok=True)
if list(store.glob('*/step_*.pt')):raise RuntimeError('Existing comparison; inspect before rerun')
source=torch.load(ROOT/'artifacts/lexical_selector/step_100.pt',weights_only=True,map_location='cpu')
model=LanguageConsistencySelector(source['expert_paths']);model.load_old_gate(source['weights'])
old=LanguageSelector.from_checkpoint(ROOT/'artifacts/lexical_selector/step_100.pt')
rows=[];targets=[];usable=[]
for folder in ['lexical_selector','lexical_selector_mining']:
 f=ROOT/'artifacts'/folder;rows.extend(torch.load(f/('training_rows.pt' if folder=='lexical_selector' else 'rows.pt'),weights_only=True)['rows']);c=torch.load(f/('training_features.pt' if folder=='lexical_selector' else 'features.pt'),weights_only=True);targets.append(c['targets']);usable.append(c['usable'])
x=[]
for start in range(0,len(rows),64):x.append(model.features([a['text'] for a in rows[start:start+64]])[0])
x=torch.cat(x);gold=torch.cat(targets);mask=torch.cat(usable)
with torch.no_grad():delta=float((model.gate(x)-old.gate(x[:,:278])).abs().max());assert delta<1e-5;assert torch.equal(model.gate(x).argmax(-1),old.gate(x[:,:278]).argmax(-1))
classes=[torch.where(mask&(gold==j))[0] for j in range(2)]
generator=torch.Generator();generator.set_state(source['torch_rng']);schedule=[torch.cat([z[torch.randint(0,len(z),(64,),generator=generator)] for z in classes]) for _ in range(100)]
torch.save({'features':x,'targets':gold,'usable':mask,'batch_ids':schedule,'rows':rows},store/'schedule.pt')
names=set()
for row in rows:names.update(row['text'][row['spans'][h]:row['spans'][h+1]+1] for h in [0,2])
(store/'training_names_seen.json').write_text(json.dumps(sorted(names)),encoding='utf-8')
report={'scope':'Frozen experts; only gate trained; exclusive-correct training labels; fresh optimizers BOTH due input-size change','initial_max_diff':delta,'initial_decisions_preserved':True,'training_class_counts':[len(z) for z in classes],'arms':{}}
for arm in ['control','consistency']:
 gate=old.gate if arm=='control' else model.gate;gate.load_state_dict(source['weights']) if arm=='control' else model.load_old_gate(source['weights']);optimizer=torch.optim.AdamW(gate.parameters(),lr=.0005);target=store/arm;target.mkdir(exist_ok=True);checks=[];r=random.Random(731928)
 for step,ids in enumerate(schedule,1):
  out=gate(x[ids,:278] if arm=='control' else x[ids]);loss=F.cross_entropy(out,gold[ids]);optimizer.zero_grad();assert torch.isfinite(loss);loss.backward();assert all(p.grad is None or torch.isfinite(p.grad).all() for p in gate.parameters());optimizer.step();assert all(torch.isfinite(p).all() for p in gate.parameters())
  path=target/f'step_{step}.pt';tmp=path.with_suffix('.tmp');torch.save({'weights':gate.state_dict(),'optimizer':optimizer.state_dict(),'step':step,'model_kind':'language_selector' if arm=='control' else 'language_consistency_selector','expert_paths':source['expert_paths'],'expert_shas':source['expert_shas'],'rng':r.getstate(),'torch_rng':torch.get_rng_state(),'schedule_file':str(store/'schedule.pt'),'next_batch_index':step,'optimizer_initialization':'fresh_both_arms','source':'lexical_selector/step_100.pt'},tmp);tmp.replace(path)
  if step%50==0:
   with torch.no_grad():pred=gate(x[:,:278] if arm=='control' else x).argmax(-1);correct=int((pred[mask]==gold[mask]).sum())
   checks.append({'step':step,'loss':float(loss.detach()),'training_correct':correct,'eligible':int(mask.sum())});print(arm,checks[-1],flush=True)
 report['arms'][arm]={'checks':checks,'gate_parameters':sum(p.numel() for p in gate.parameters())};(ROOT.parents[1]/'outputs/TSI_SELEKTOR_SPOJNOSC_POROWNANIE.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
