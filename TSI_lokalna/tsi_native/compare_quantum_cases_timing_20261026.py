"""Classical/quantum evidence readouts: harder language variants and paired timing."""
import hashlib,json,random,statistics,time,torch
from pathlib import Path
from torch.nn import functional as F
from entry_memory_runtime import restore_entry_runtime,entry_evidence_features
from adaptive_conversation_context import build_prompt
from unified_conversation import fresh_state
from quantum_reservoir_probe import reservoir

W=Path(__file__).resolve().parent;P=W/'crossed-source-training-20261025-completed-v1';Q=W/'quantum-evidence-probe-20261026-v1'
R=W/'quantum-case-timing-20261026-v1';R.mkdir(exist_ok=True)
assert not (R/'result.json').exists(),'Preserve previous comparison'
torch.set_num_threads(2);torch.manual_seed(261027)
bundle=torch.load(Q/'quantum-readout.pt',map_location='cpu',weights_only=True)
assert hashlib.sha256((P/'candidate.pt').read_bytes()).hexdigest()==bundle['source_checkpoint_sha256']
runtime,guard=restore_entry_runtime(torch.load(P/'candidate.pt',map_location='cpu',weights_only=True))
source=runtime.encoders.eval().requires_grad_(False);runtime.decoder.eval().requires_grad_(False);tok=source._tokenizer
data=json.loads((P/'data.json').read_text(encoding='utf-8'));labels=bundle['labels'];n=len(data['train'])
@torch.no_grad()
def features(row):
 enc=tok.encode(row['prompt']);ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+enc.ids+[tok.token_to_id('[ASSISTANT]')]
 out,_=entry_evidence_features(source,runtime.decoder.entry_address,torch.tensor([ids]),torch.tensor([len(ids)]),include_scope=True,include_absence=True,evidence_scope=True)
 return out.double()
def small(X):
 return (((X-bundle['full_mean'])/bundle['full_scale'])@bundle['pca'].T-bundle['small_mean'])/bundle['small_scale']
gen=torch.Generator().manual_seed(43);random_weight=torch.randn(8,23,generator=gen,dtype=torch.float64)/8**.5;random_bias=torch.randn(23,generator=gen,dtype=torch.float64)
X=torch.cat([features(row) for row in data['train']]);Z=torch.tanh(small(X)@random_weight+random_bias);mean=Z.mean(0);scale=Z.std(0,unbiased=False).clamp_min(1e-3);Z=(Z-mean)/scale
y=torch.tensor([labels.index(row['answer']) for row in data['train']]);Y=F.one_hot(y,3).double();bias=Y.mean(0)
weight=torch.linalg.solve(Z.T@Z+.001*torch.eye(23,dtype=torch.float64),Z.T@(Y-bias))
classic=dict(random_weight=random_weight,random_bias=random_bias,mean=mean,scale=scale,weight=weight,bias=bias)
torch.save(classic,R/'classical-readout.pt')
@torch.no_grad()
def predict(X,quantum):
 z=small(X)
 if quantum:
  z=reservoir(z,depth=bundle['config']['depth'],seed=bundle['config']['seed'])
  return ((z-bundle['feature_mean'])/bundle['feature_scale']@bundle['readout_weight']+bundle['readout_bias']).argmax(-1)
 return ((torch.tanh(z@classic['random_weight']+classic['random_bias'])-classic['mean'])/classic['scale']@classic['weight']+classic['bias']).argmax(-1)
def form(sources,question,answer,case_type):
 state=fresh_state();state['relational']=[dict(source=s) for s in sources];state['turns']=[]
 prompt,_=build_prompt(state,question,'other',runtime.tokenizer,role_tokens=getattr(runtime,'conversation_role_tokens',False))
 return dict(prompt=prompt,sources=sources,question=question,answer=answer,case_type=case_type)
extra=[]
for name in ('branik','felnor','kumes','zeral'):
 other='obiektobok';question=f'Co oznacza {name}?'
 buildings=[f'{name} to stara budowla.',f'{name} to duża budowla z kamienia.',f'{name} oznacza budowlę.',f'{name} to budowla stojąca nad rzeką.']
 machines=[f'{name} to mały mechanizm.',f'{name} to precyzyjny mechanizm w drzwiach.',f'{name} oznacza mechanizm.',f'{name} to mechanizm otwierający drzwi.']
 for s in buildings:extra.append(form([s],question,'Budowla.','expanded_building'))
 for s in machines:extra.append(form([s],question,'Mechanizm.','expanded_mechanism'))
 for a,b in ((buildings[0],buildings[1]),(machines[0],machines[1])):extra.append(form([a,b],question,'Budowla.' if a in buildings else 'Mechanizm.','consistent_paraphrases'))
 extra.append(form([buildings[0],machines[1]],question,'Doprecyzuj znaczenie.','conflicting_paraphrases'))
 extra.append(form([machines[1],buildings[0]],question,'Doprecyzuj znaczenie.','conflict_reversed'))
 extra.append(form([f'{other} to mechanizm.',buildings[1]],question,'Budowla.','expanded_with_distractor'))
 extra.append(form([machines[0],machines[0]],question,'Mechanizm.','expanded_repeated'))
 extra.append(form([],question,'Doprecyzuj znaczenie.','missing'))
 extra.append(form([f'{other} to budowla.'],question,'Doprecyzuj znaczenie.','unrelated_only'))
rows=data['held']+data['novel']+extra;vectors=torch.cat([features(row) for row in rows]);qpred=predict(vectors,True);cpred=predict(vectors,False)
records=[];groups={}
for i,(row,q,c) in enumerate(zip(rows,qpred,cpred)):
 origin='held' if i<112 else 'novel' if i<140 else 'stress';expected=row['answer'];name=origin+'/'+row['case_type'];g=groups.setdefault(name,dict(total=0,quantum_correct=0,classical_correct=0));g['total']+=1;g['quantum_correct']+=int(labels[int(q)]==expected);g['classical_correct']+=int(labels[int(c)]==expected)
 records.append(dict(split=origin,case_type=row['case_type'],question=row['question'],sources=row['sources'],expected=expected,quantum=labels[int(q)],classical=labels[int(c)]))
(R/'cases.json').write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(phase='case_comparison',groups=groups)),flush=True)
# Warm up both paths, alternate order, time single requests rather than batches.
sample=vectors[0:1]
for _ in range(10):predict(sample,False);predict(sample,True)
timing={False:[],True:[]};order_rng=random.Random(261027)
for _ in range(100):
 order=[False,True];order_rng.shuffle(order)
 for quantum in order:
  t=time.perf_counter();predict(sample,quantum);timing[quantum].append((time.perf_counter()-t)*1000)
end_to_end={False:[],True:[]}
representatives=[rows[i] for i in (0,4,8,16,32,40,44,48,56,96,140,150)]
for _ in range(3):
 for row in representatives:
  order=[False,True];order_rng.shuffle(order)
  for quantum in order:
   t=time.perf_counter();x=features(row);predict(x,quantum);end_to_end[quantum].append((time.perf_counter()-t)*1000)
def stats(values):
 ordered=sorted(values)
 return dict(n=len(values),mean_ms=statistics.mean(values),median_ms=statistics.median(values),p95_ms=ordered[min(len(values)-1,int(.95*len(values)))])
timing_result={name:dict(readout_only=stats(timing[k]),complete_evidence_request=stats(end_to_end[k])) for k,name in ((False,'classical'),(True,'quantum_simulated'))}
assert guard.verify()
result=dict(scope='Meaning/uncertainty readout, not free-form sentence generation',mode='Four-qubit exact CPU state-vector simulation',source_checkpoint_sha256=bundle['source_checkpoint_sha256'],held_and_stress_not_used_for_training_or_selection=True,groups=groups,stress_n=len(extra),timing=timing_result,timing_condition='Warm processes, two torch CPU threads, randomized paired order; excludes model loading and neural sentence generation',production_changed=False)
(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
