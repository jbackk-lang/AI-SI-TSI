"""Paired warm latency for full classical evidence and the selected QRC."""
import json,random,statistics,time,torch
from pathlib import Path
from torch.nn import functional as F
from entry_memory_runtime import restore_entry_runtime,entry_evidence_features
from quantum_reservoir_probe import reservoir
from adaptive_conversation_context import build_prompt
from unified_conversation import fresh_state
W=Path(__file__).resolve().parent;P=W/'crossed-source-training-20261025-completed-v1';R=W/'quantum-case-timing-20261026-v1';Q=W/'quantum-evidence-probe-20261026-v1'
torch.set_num_threads(2)
b=torch.load(Q/'quantum-readout.pt',map_location='cpu',weights_only=True);cache=torch.load(R/'evidence-features.pt',map_location='cpu',weights_only=True);n=cache['train_n'];X=cache['features'];labels=b['labels']
data=json.loads((P/'data.json').read_text(encoding='utf-8'));Y=F.one_hot(torch.tensor([labels.index(r['answer']) for r in data['train']]),3).double();ym=Y.mean(0)
z=(X-b['full_mean'])/b['full_scale'];mean=z[:n].mean(0);scale=z[:n].std(0,unbiased=False).clamp_min(1e-3);z=(z-mean)/scale;weight=torch.linalg.solve(z[:n].T@z[:n]+.01*torch.eye(z.shape[1],dtype=torch.float64),z[:n].T@(Y-ym))
torch.save(dict(source_checkpoint_sha256=b['source_checkpoint_sha256'],full_mean=b['full_mean'],full_scale=b['full_scale'],feature_mean=mean,feature_scale=scale,weight=weight,bias=ym,labels=labels),R/'full-classical-readout.pt')
runtime,guard=restore_entry_runtime(torch.load(P/'candidate.pt',map_location='cpu',weights_only=True));source=runtime.encoders.eval().requires_grad_(False);tok=source._tokenizer
@torch.no_grad()
def feature(row):
 enc=tok.encode(row['prompt']);ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+enc.ids+[tok.token_to_id('[ASSISTANT]')]
 v,_=entry_evidence_features(source,runtime.decoder.entry_address,torch.tensor([ids]),torch.tensor([len(ids)]),include_scope=True,include_absence=True,evidence_scope=True)
 return v.double()
@torch.no_grad()
def predict(X,quantum):
 z=(X-b['full_mean'])/b['full_scale']
 if not quantum:return ((z-mean)/scale@weight+ym).argmax(-1)
 small=(z@b['pca'].T-b['small_mean'])/b['small_scale'];q=reservoir(small,depth=b['config']['depth'],seed=b['config']['seed'])
 return ((q-b['feature_mean'])/b['feature_scale']@b['readout_weight']+b['readout_bias']).argmax(-1)
values={False:[],True:[]};complete={False:[],True:[]};rng=random.Random(261028);sample=X[n:n+1]
for _ in range(10):predict(sample,False);predict(sample,True)
for _ in range(100):
 order=[False,True];rng.shuffle(order)
 for q in order:
  start=time.perf_counter();predict(sample,q);values[q].append((time.perf_counter()-start)*1000)
rows=[data['held'][i] for i in (0,4,8,16,32,40,44,48,56,96)]
for _ in range(4):
 for row in rows:
  order=[False,True];rng.shuffle(order)
  for q in order:
   start=time.perf_counter();predict(feature(row),q);complete[q].append((time.perf_counter()-start)*1000)
def stats(values):
 s=sorted(values)
 return dict(n=len(s),median_ms=statistics.median(s),mean_ms=statistics.mean(s),p95_ms=s[min(len(s)-1,int(.95*len(s)))])
result={label:dict(readout_only=stats(values[q]),complete_evidence_request=stats(complete[q])) for q,label in ((False,'classical_full'),(True,'quantum_simulated'))}
assert guard.verify()
(R/'full-classical-quantum-timing.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
