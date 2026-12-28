from pathlib import Path
import copy,json,random,torch
torch.set_num_threads(2)
parameter=torch.nn.Parameter(torch.tensor([0.]))
optimizer=torch.optim.AdamW([parameter],lr=.1,weight_decay=0)
for _ in range(8):
 optimizer.zero_grad();((parameter-1)**2).sum().backward();optimizer.step()
trained=parameter.detach().clone();state=copy.deepcopy(optimizer.state_dict());results={}
for kind in ('shared_state','fresh_state'):
 p=torch.nn.Parameter(trained.clone());opt=torch.optim.AdamW([p],lr=.025,weight_decay=0)
 if kind=='shared_state':
  opt.load_state_dict(copy.deepcopy(state));opt.param_groups[0]['lr']=.025
 before=float(p.detach().square().sum());opt.zero_grad();p.square().sum().backward();opt.step()
 after=float(p.detach().square().sum());results[kind]=dict(old_loss_before=before,old_loss_after=after,improved=after<before)
rng=random.Random(251201);rng.sample(range(80),12);seen=[]
for _ in range(8):
 seen.extend(rng.sample(range(80),2));rng.sample(range(56),1);rng.sample(range(56,83),1)
result=dict(synthetic_example_not_tsi_diagnosis=True,optimizer_probe=results,accepted_round_one_exposures=len(seen),accepted_round_one_distinct_examples=len(set(seen)),training_examples_total=80)
W=Path(__file__).resolve().parent;R=W/'training-literature-audit-20261025';R.mkdir(exist_ok=True)
(R/'optimizer-probe.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))
