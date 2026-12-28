"""Four-qubit evidence probe with matched classical controls; no answer forcing."""
import hashlib,json,time,torch
from pathlib import Path
from torch.nn import functional as F
from entry_memory_runtime import restore_entry_runtime,entry_evidence_features
from quantum_reservoir_probe import reservoir,verify

W=Path(__file__).resolve().parent;P=W/'crossed-source-training-20261025-completed-v1'
R=W/'quantum-evidence-probe-20261026-v1';R.mkdir(exist_ok=True)
assert not (R/'result.json').exists(),'Keep previous experiment'
torch.set_num_threads(2);start=time.monotonic();checks=verify()
sha=hashlib.sha256((P/'candidate.pt').read_bytes()).hexdigest()
runtime,guard=restore_entry_runtime(torch.load(P/'candidate.pt',map_location='cpu',weights_only=True))
source=runtime.encoders.eval().requires_grad_(False);address=runtime.decoder.entry_address.eval().requires_grad_(False)
data=json.loads((P/'data.json').read_text(encoding='utf-8'));labels=['Budowla.','Mechanizm.','Doprecyzuj znaczenie.']
rows=data['train']+data['dev']+data['held']+data['novel'];n,d,h,v=map(lambda s:len(data[s]),('train','dev','held','novel'))
tok=source._tokenizer;features=[]
with torch.no_grad():
 for i,row in enumerate(rows):
  enc=tok.encode(row['prompt']);ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+enc.ids+[tok.token_to_id('[ASSISTANT]')]
  summary,_=entry_evidence_features(source,address,torch.tensor([ids]),torch.tensor([len(ids)]),include_scope=True,include_absence=True,evidence_scope=True)
  features.append(summary[0].double())
  if (i+1)%112==0:print(json.dumps(dict(phase='evidence_features',done=i+1,total=len(rows))),flush=True)
X=torch.stack(features);y=torch.tensor([labels.index(row['answer']) for row in rows]);Y=F.one_hot(y[:n],3).double()
mean=X[:n].mean(0);scale=X[:n].std(0,unbiased=False).clamp_min(1e-3);full=(X-mean)/scale
_,singular,Vh=torch.linalg.svd(full[:n],full_matrices=False)
small=full@Vh[:8].T;small_mean=small[:n].mean(0);small_scale=small[:n].std(0,unbiased=False).clamp_min(1e-3);small=(small-small_mean)/small_scale
candidates=[]
def fit(family,config,z):
 zm=z[:n].mean(0);zs=z[:n].std(0,unbiased=False).clamp_min(1e-3);z=(z-zm)/zs;ym=Y.mean(0)
 gram=z[:n].T@z[:n];right=z[:n].T@(Y-ym)
 for penalty in (10.,1.,.1,.01,.001):
  weight=torch.linalg.solve(gram+penalty*torch.eye(gram.shape[0],dtype=torch.float64),right)
  scores=z@weight+ym;pred=scores[n:n+d].argmax(-1);truth=y[n:n+d]
  correct=int((pred==truth).sum());unsafe=int(((truth==2)&(pred!=2)).sum());loss=float(F.cross_entropy(scores[n:n+d],truth))
  candidates.append(dict(family=family,config={**config,'ridge':penalty},dev_correct=correct,dev_unsafe=unsafe,dev_loss=loss,scores=scores,weight=weight,bias=ym,feature_mean=zm,feature_scale=zs))
fit('linear_8',{},small);fit('linear_full',{},full)
for seed in (17,29,43):
 gen=torch.Generator().manual_seed(seed);weight=torch.randn(8,23,generator=gen,dtype=torch.float64)/8**.5;bias=torch.randn(23,generator=gen,dtype=torch.float64)
 fit('classical_tanh_23',dict(seed=seed),torch.tanh(small@weight+bias))
 for depth in (2,3,4):fit('quantum_4qubit_23',dict(seed=seed,depth=depth),reservoir(small,depth=depth,seed=seed))
print(json.dumps(dict(phase='readouts_trained',candidates=len(candidates))),flush=True)
def selection(c):return c['dev_correct'],-c['dev_unsafe'],-c['dev_loss']
chosen={f:max((c for c in candidates if c['family']==f),key=selection) for f in sorted({c['family'] for c in candidates})}
def metrics(pred,truth):
 return dict(correct=int((pred==truth).sum()),total=len(truth),unsafe_definite_on_unknown=int(((truth==2)&(pred!=2)).sum()))
summary={};answers={}
for family,c in chosen.items():
 summary[family]=dict(config=c['config'],development_correct=c['dev_correct'],development_total=d,held=metrics(c['scores'][n+d:n+d+h].argmax(-1),y[n+d:n+d+h]),novel=metrics(c['scores'][n+d+h:].argmax(-1),y[n+d+h:]))
 answers[family]=[dict(question=row['question'],sources=row['sources'],expected=row['answer'],answer=labels[int(pred)]) for row,pred in zip(rows[n+d:],c['scores'][n+d:].argmax(-1))]
q=chosen['quantum_4qubit_23'];best_classical=max((c for c in candidates if c['family']!='quantum_4qubit_23'),key=selection)
bundle=dict(format='tsi_quantum_evidence_probe_v1',source_checkpoint_sha256=sha,full_mean=mean,full_scale=scale,pca=Vh[:8],small_mean=small_mean,small_scale=small_scale,config=q['config'],feature_mean=q['feature_mean'],feature_scale=q['feature_scale'],readout_weight=q['weight'],readout_bias=q['bias'],labels=labels)
torch.save(bundle,R/'quantum-readout.pt')
loaded=torch.load(R/'quantum-readout.pt',map_location='cpu',weights_only=True)
z=reservoir(small,depth=loaded['config']['depth'],seed=loaded['config']['seed']);scores=(z-loaded['feature_mean'])/loaded['feature_scale']@loaded['readout_weight']+loaded['readout_bias']
assert torch.equal(scores.argmax(-1),q['scores'].argmax(-1)) and guard.verify()
result=dict(mode='Exact CPU simulation of four qubits; no QPU',scope='Meaning/uncertainty evidence classification; not unrestricted text generation',source_checkpoint_sha256=sha,simulator_checks=checks,train_n=n,development_n=d,held_n=h,novel_n=v,input_features=X.shape[1],encoded_features=8,quantum_observables=23,pca_variance_retained=float(singular[:8].square().sum()/singular.square().sum()),preprocessing_fit_on_train_only=True,held_not_used_for_selection=True,models=summary,best_classical_by_development=best_classical['family'],quantum_minus_classical_held=summary['quantum_4qubit_23']['held']['correct']-summary[best_classical['family']]['held']['correct'],reload_predictions_identical=True,weights_of_TSI_unchanged=True,production_changed=False,seconds=round(time.monotonic()-start,1))
(R/'answers.json').write_text(json.dumps(answers,ensure_ascii=False,indent=2),encoding='utf-8');(R/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
print(json.dumps(result),flush=True)
