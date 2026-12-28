"""TSI frozen representations -> four-qubit simulator -> trained readout.

Three-choice meaning/clarification probe, not an unrestricted text generator.
All normalization/PCA fits and readout training use train only. Hyperparameters
use development only. Held predictions are produced after model selection.
"""
from pathlib import Path
import hashlib,json,time,torch
from torch.nn import functional as F
from matrix_memory_runtime import restore_matrix_runtime
from source_role_groups import source_role_groups
from quantum_reservoir_probe import reservoir,verify
W=Path(__file__).resolve().parent;R=W/'quantum-source-probe-20261025-v1';R.mkdir(exist_ok=True)
assert not (R/'result.json').exists(),'Preserve previous results'
torch.set_num_threads(2);started=time.monotonic();checks=verify()
parent=W/'matrix-memory-warmup-20261025-v1';cp_path=parent/'candidate.pt'
sha=hashlib.sha256(cp_path.read_bytes()).hexdigest()
data=json.loads((parent/'data.json').read_text(encoding='utf-8'))
rows=data['train']+data['dev']+data['held'];n=len(data['train']);d=len(data['dev']);h=len(data['held'])
labels=['Budowla.','Mechanizm.','Doprecyzuj znaczenie.']
y=torch.tensor([labels.index(row['answer']) for row in rows]);Y=F.one_hot(y[:n],3).double()
data_sha=hashlib.sha256(json.dumps(rows,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
cache_path=R/'frozen-features.pt'
if cache_path.exists():
 cache=torch.load(cache_path,map_location='cpu',weights_only=True)
 assert cache['checkpoint_sha256']==sha and cache['data_sha256']==data_sha
 X=cache['features']
else:
 raw=torch.load(cp_path,map_location='cpu',weights_only=True);runtime,guard=restore_matrix_runtime(raw)
 source=runtime.encoders.eval().requires_grad_(False);source.coupling_enabled=False;tok=source._tokenizer
 vectors=[]
 with torch.no_grad():
  for i,row in enumerate(rows):
   enc=tok.encode(row['prompt']);ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+enc.ids+[tok.token_to_id('[ASSISTANT]')]
   x=torch.tensor([ids]);p=torch.tensor([len(ids)]);g=torch.tensor([source_role_groups(row['prompt'],enc)])
   first=source.cores[0].represent(x,p,g)[1];second=source.cores[1].represent(x,p,g)[1]
   q=source.question_roles(x,p);embedding=source.cores[1].base.embedding(x)
   question=(embedding*q[:,:,None]).sum(1)/q.sum(1).clamp_min(1)[:,None]
   pools=[(second*(g==sid)[:,:,None]).sum(1)/(g==sid).sum(1).clamp_min(1)[:,None] for sid in (1,2)]
   vectors.append(torch.cat((first[:,-1],second[:,-1],question,*pools),-1)[0].double())
   if (i+1)%14==0:print(json.dumps(dict(phase='frozen_TSI_features',done=i+1,total=len(rows))),flush=True)
 X=torch.stack(vectors);assert guard.verify()
 torch.save(dict(features=X,checkpoint_sha256=sha,data_sha256=data_sha),cache_path)

def standardized(z):
 mean=z[:n].mean(0);scale=z[:n].std(0,unbiased=False).clamp_min(1e-3)
 return (z-mean)/scale
full=standardized(X)
_,singular,Vh=torch.linalg.svd(full[:n],full_matrices=False)
small=standardized(full@Vh[:8].T)
quadratic=torch.cat([small]+[(small[:,i]*small[:,j])[:,None] for i in range(8) for j in range(i,8)],-1)
regularization=(100.,10.,1.,.1,.01,.001,.0001)

def evaluate(pred,truth,offset=0):
 result=dict(correct=int((pred==truth).sum()),total=len(truth))
 result['per_class']={labels[i]:dict(correct=int(((pred==truth)&(truth==i)).sum()),total=int((truth==i).sum())) for i in range(3)}
 if len(truth)%14==0:
  result['complete_opposite_pairs']=sum(int(pred[a+2*i]==truth[a+2*i] and pred[a+2*i+1]==truth[a+2*i+1]) for a in range(0,len(truth),14) for i in range(5))
  result['pair_total']=len(truth)//14*5
 return result

def linear_scores(features,penalty,targets=Y):
 z=standardized(features);ym=targets.mean(0)
 dual=torch.linalg.solve(z[:n]@z[:n].T+penalty*torch.eye(n,dtype=torch.float64),targets-ym)
 return z@z[:n].T@dual+ym

def rbf_scores(penalty,gamma,targets=Y):
 distance=torch.cdist(small,small[:n]).square()
 K=torch.exp(-gamma*distance)
 train_col=K[:n].mean(0);grand=K[:n].mean()
 centered=K-K.mean(1,keepdim=True)-train_col[None]+grand
 ym=targets.mean(0);dual=torch.linalg.solve(centered[:n]+penalty*torch.eye(n,dtype=torch.float64),targets-ym)
 return centered@dual+ym

candidates=[]
def register(family,config,scores,features=None):
 dev=evaluate(scores[n:n+d].argmax(-1),y[n:n+d])
 candidates.append(dict(family=family,config=config,dev=dev,scores=scores,features=features))

for family,features in [('linear_8',small),('linear_full',full),('quadratic_8',quadratic)]:
 for penalty in regularization:register(family,dict(ridge=penalty),linear_scores(features,penalty),features)
for gamma in (.01,.03,.1,.3,1.):
 for penalty in regularization:register('rbf_8',dict(ridge=penalty,gamma=gamma),rbf_scores(penalty,gamma))
for depth in (2,3,4):
 for seed in (17,29,43):
  quantum=reservoir(small,depth=depth,seed=seed)
  for penalty in regularization:register('qrc_4qubit',dict(ridge=penalty,depth=depth,seed=seed),linear_scores(quantum,penalty),quantum)
 print(json.dumps(dict(phase='quantum_candidates',depth=depth)),flush=True)

def key(record):return record['dev']['correct'],record['dev'].get('complete_opposite_pairs',0)
chosen={family:max([r for r in candidates if r['family']==family],key=key) for family in sorted({r['family'] for r in candidates})}
best_classical=max([r for r in candidates if r['family']!='qrc_4qubit'],key=key)
quantum=chosen['qrc_4qubit']
summary={};answers={}
for family,record in chosen.items():
 pred=record['scores'][n+d:].argmax(-1)
 summary[family]=dict(config=record['config'],development=record['dev'],held=evaluate(pred,y[n+d:]))
 answers[family]=[dict(question=row['question'],sources=row['sources'],expected=row['answer'],answer=labels[int(answer)],correct=int(answer)==int(truth)) for row,answer,truth in zip(data['held'],pred,y[n+d:])]

# A label-permutation negative control with the already-selected circuit/config.
perm=torch.randperm(n,generator=torch.Generator().manual_seed(614))
negative=linear_scores(quantum['features'],quantum['config']['ridge'],targets=Y[perm])[n+d:].argmax(-1)
result=dict(checkpoint_sha256=sha,data_sha256=data_sha,simulator_tests=checks,mode='Exact CPU state-vector simulation, four qubits, no QPU',scope='Three-choice source-meaning/clarification readout, not free-form generation',train_n=n,dev_n=d,held_n=h,full_input_features=X.shape[1],quantum_input_features=8,observables=23,pca_retained_variance=float(singular[:8].square().sum()/singular.square().sum()),all_preprocessing_fit_on_train_only=True,selection_uses='development exact score, then complete opposite pairs; held not used',models=summary,best_classical_by_development=best_classical['family'],quantum_minus_selected_classical_held=summary['qrc_4qubit']['held']['correct']-summary[best_classical['family']]['held']['correct'],permuted_training_labels_control=evaluate(negative,y[n+d:]),seconds=round(time.monotonic()-started,1),production_changed=False,original_TSI_weights_changed=False)
(R/'answers.json').write_text(json.dumps(answers,ensure_ascii=False,indent=2),encoding='utf-8')
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False),flush=True)
