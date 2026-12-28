"""Audit other preselected classical controls on the same untouched stress cases."""
import json,torch
from pathlib import Path
from torch.nn import functional as F
from entry_memory_runtime import restore_entry_runtime,entry_evidence_features
from adaptive_conversation_context import build_prompt
from unified_conversation import fresh_state
W=Path(__file__).resolve().parent;P=W/'crossed-source-training-20261025-completed-v1';Q=W/'quantum-evidence-probe-20261026-v1';R=W/'quantum-case-timing-20261026-v1'
torch.set_num_threads(2)
bundle=torch.load(Q/'quantum-readout.pt',map_location='cpu',weights_only=True);runtime,guard=restore_entry_runtime(torch.load(P/'candidate.pt',map_location='cpu',weights_only=True));source=runtime.encoders.eval().requires_grad_(False);tok=source._tokenizer
data=json.loads((P/'data.json').read_text(encoding='utf-8'));cases=json.loads((R/'cases.json').read_text(encoding='utf-8'));rows=list(data['train'])
for case in cases:
 state=fresh_state();state['relational']=[dict(source=s) for s in case['sources']];state['turns']=[]
 prompt,_=build_prompt(state,case['question'],'other',runtime.tokenizer,role_tokens=getattr(runtime,'conversation_role_tokens',False));rows.append(dict(prompt=prompt,answer=case['expected']))
vectors=[]
with torch.no_grad():
 for row in rows:
  enc=tok.encode(row['prompt']);ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+enc.ids+[tok.token_to_id('[ASSISTANT]')]
  out,_=entry_evidence_features(source,runtime.decoder.entry_address,torch.tensor([ids]),torch.tensor([len(ids)]),include_scope=True,include_absence=True,evidence_scope=True);vectors.append(out[0].double())
X=torch.stack(vectors);n=len(data['train']);labels=bundle['labels'];Y=F.one_hot(torch.tensor([labels.index(row['answer']) for row in data['train']]),3).double();ym=Y.mean(0)
full=(X-bundle['full_mean'])/bundle['full_scale'];small=(full@bundle['pca'].T-bundle['small_mean'])/bundle['small_scale'];result={}
initial=json.loads((Q/'result.json').read_text(encoding='utf-8'))
for family,features in [('linear_8',small),('linear_full',full)]:
 penalty=initial['models'][family]['config']['ridge'];mean=features[:n].mean(0);scale=features[:n].std(0,unbiased=False).clamp_min(1e-3);z=(features-mean)/scale
 weight=torch.linalg.solve(z[:n].T@z[:n]+penalty*torch.eye(z.shape[1],dtype=torch.float64),z[:n].T@(Y-ym));pred=(z[n:]@weight+ym).argmax(-1)
 groups={}
 for case,prediction in zip(cases,pred):
  group=groups.setdefault(case['split'],dict(correct=0,total=0));group['total']+=1;group['correct']+=int(labels[int(prediction)]==case['expected'])
 result[family]=dict(config=initial['models'][family]['config'],groups=groups)
torch.save(dict(features=X,train_n=n,cases=cases,source_checkpoint_sha256=bundle['source_checkpoint_sha256']),R/'evidence-features.pt')
assert guard.verify()
report=dict(models=result,hyperparameters_preselected_on_development_before_stress=True,stress_not_used_to_select_model=True)
(R/'additional-classical-controls.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
