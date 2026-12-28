from pathlib import Path
import torch,json,hashlib
from system import TSISystem
from word_endpoint_readout import WordEndpointReadout
ROOT=Path(__file__).parent;torch.set_num_threads(1);STORE=ROOT/'artifacts/endpoint_readout_comparison';OUT=ROOT.parents[1]/'outputs/TSI_OPERATOR_ODCZYT_PELNA_KONTROLA.json'
if OUT.exists():raise RuntimeError('Existing completed report')
schedule=torch.load(STORE/'schedule.pt',weights_only=True);source=ROOT/'artifacts/best/word_operator_control_50.pt';assert hashlib.sha256(source.read_bytes()).hexdigest()==schedule['source_sha'];system=TSISystem(source)
models={'source':system.language,'native_control':TSISystem(STORE/'native_control/step_50.pt').language}
cp=torch.load(STORE/'endpoint/step_50.pt',weights_only=True);endpoint=WordEndpointReadout(system.language.memory);endpoint.load_trainable_state(cp['weights']);models['endpoint']=endpoint
# TRAIN fit uses only rows actually consumed by saved batches, unique exact texts.
used={}
for step in range(1,51):
 cps=[torch.load(STORE/arm/f'step_{step}.pt',weights_only=True) for arm in ['native_control','endpoint']]
 assert cps[0]['last_batch']==cps[1]['last_batch']
 for r in cps[0]['last_batch']:used.setdefault(r['text'],dict(r,variant=r.get('variant','replay')))
sets={'held_names':schedule['held_rows'],'consumed_train':list(used.values())};reports={}
for split,rows in sets.items():
 arrays={}
 for arm,model in models.items():
  model.eval();correct=[];ops=[];losses=[];deltas=[]
  with torch.no_grad():
   for start in range(0,len(rows),64):
    batch=rows[start:start+64];o,p,t=model([r['text'] for r in batch]);gold=torch.tensor([r['operator'] for r in batch]);losses.extend(torch.nn.functional.cross_entropy(o,gold,reduction='none').tolist());ops.extend((o.argmax(-1)==gold).tolist())
    if arm=='endpoint':deltas.extend((endpoint.endpoint_mix.tanh()*endpoint.context_states['endpoint_delta']).norm(dim=-1).tolist())
    for j,r in enumerate(batch):
     n=1 if r['operator'] in [0,6] else 2;expected=[r['text'][a:b+1] for a,b in [r['spans'][:2],r['spans'][2:]]][:n];actual=[t[j][int(k)][0] for k in p[j].argmax(-1)[:n]];correct.append(ops[-len(batch)+j] and actual==expected)
  arrays[arm]=dict(exact=correct,operator=ops,loss=losses,mean_effective_logit_delta=sum(deltas)/len(deltas) if deltas else None)
 groups={}
 for group in sorted(set(r.get('variant','replay') for r in rows)):
  ids=[i for i,r in enumerate(rows) if r.get('variant','replay')==group];groups[group]={}
  for arm,v in arrays.items():
   baseline=arrays['source']['exact'];groups[group][arm]=dict(n=len(ids),exact=sum(v['exact'][i] for i in ids),operator=sum(v['operator'][i] for i in ids),mean_ce=sum(v['loss'][i] for i in ids)/len(ids),lost=sum(baseline[i] and not v['exact'][i] for i in ids),gained=sum(not baseline[i] and v['exact'][i] for i in ids))
 reports[split]=dict(n=len(rows),groups=groups,arrays=arrays)
assert hashlib.sha256(source.read_bytes()).hexdigest()==schedule['source_sha']
OUT.write_text(json.dumps(dict(scope='READONLY full name-held TRAIN-family transfer and actual consumed TRAIN fit, not final independent verification. Same50batches verified. Correctness is operator plus required name arguments, not token-occurrence equality. No further training/activation.',source_sha=schedule['source_sha'],same_batches_all50=True,endpoint_mix=float(endpoint.endpoint_mix),splits=reports),indent=2),encoding='utf-8');print(json.dumps({s:v['groups'] for s,v in reports.items()}),flush=True)
