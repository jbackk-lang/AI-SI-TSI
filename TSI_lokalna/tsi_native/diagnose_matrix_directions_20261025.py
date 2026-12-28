"""Classical gradient-Gram diagnostic inspired by data-dependent capacity work.

This is neither QFIM nor a theorem about global model capacity. It measures a
small observed-label gradient sample for the 1344-parameter memory projection.
No downloaded code is executed and no checkpoint weights are changed.
"""
from pathlib import Path
import hashlib,json,time,torch
from torch.nn import functional as F
from matrix_memory_runtime import restore_matrix_runtime,matrix_memory_features
from source_role_groups import source_role_groups
W=Path(__file__).resolve().parent;R=W/'matrix-direction-audit-20261025-v1';R.mkdir(exist_ok=True)
torch.set_num_threads(2)
path=W/'matrix-memory-warmup-20261025-v1/candidate.pt'
raw=torch.load(path,map_location='cpu',weights_only=True);runtime,guard=restore_matrix_runtime(raw)
source=runtime.encoders.eval().requires_grad_(False);source.coupling_enabled=False
decoder=runtime.decoder.eval().requires_grad_(False);projection=decoder.matrix_memory_projection;projection.requires_grad_(True)
tok=runtime.tokenizer;st=source._tokenizer
data=json.loads((W/'matrix-memory-warmup-20261025-v1/data.json').read_text(encoding='utf-8'))
samples=[('new',i,data['train'][i]) for i in (0,1,14,15,28,29,42,43,10,11,12,13)]+[('old',i,data['protected'][i]) for i in range(48,56)]
gradients=[];records=[];feature_gram=torch.zeros(7,7,dtype=torch.float64);feature_sum=torch.zeros(7,dtype=torch.float64);feature_n=0;started=time.monotonic()
for family,index,row in samples:
 enc=st.encode(row['prompt']);x=torch.tensor([[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]])
 prefixes=torch.tensor([x.shape[1]]);groups=torch.tensor([source_role_groups(row['prompt'],enc)])
 with torch.no_grad():
  first=source.cores[0].represent(x,prefixes,groups)[1];second=source.cores[1].represent(x,prefixes,groups)[1]
  features,present=matrix_memory_features(source,x,prefixes,groups,second)
  memory=torch.cat((first,second),1)
 valid=torch.ones_like(x,dtype=torch.bool);valid[:,:2]=False;valid[:,-1]=False;pad=~torch.cat((valid,valid),1)
 f=features[valid].double();feature_gram+=f.T@f;feature_sum+=f.sum(0);feature_n+=len(f)
 residual=projection(features)*present;memory=memory+torch.cat((residual,residual),1)
 word=row.get('word')
 if word is not None and not row.get('withheld'):memory=decoder.condition_memory(memory,word,groups,pad)
 prefix=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(row['decoder_prompt']).ids+[tok.token_to_id('[ASSISTANT]')]
 gold=tok.encode(row['answer']).ids+[tok.token_to_id('[EOS]')]
 z=decoder(torch.tensor([prefix+gold[:-1]]),memory,pad,memory_word=word)[0,len(prefix)-1:]
 loss=F.cross_entropy(z,torch.tensor(gold));grad=torch.autograd.grad(loss,projection.weight)[0].flatten().detach().double();gradients.append(grad)
 records.append(dict(family=family,index=index,question=row.get('question'),loss=float(loss.detach()),gradient_norm=float(grad.norm())))
 if len(records)%5==0:print(json.dumps(dict(phase='sensitivity_audit',done=len(records),total=len(samples))),flush=True)
def spectrum(gram):
 vals=torch.linalg.eigvalsh((gram+gram.T)/2).clamp_min(0);trace=float(vals.sum());maximum=float(vals.max())
 return dict(relative_rank_1e_6=int((vals>max(maximum*1e-6,1e-30)).sum()),participation_rank=trace*trace/float(vals.square().sum()) if trace else 0.,eigenvalues=vals.tolist())
G=torch.stack(gradients);norms=G.norm(dim=-1);unit=G/norms.clamp_min(1e-30)[:,None];cosines=unit@unit.T
centered=(feature_gram-feature_sum[:,None]*feature_sum[None,:]/feature_n)/feature_n
result=dict(checkpoint_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),method='Observed-label mean-token-loss gradient Gram; NOT quantum Fisher or exact model Fisher',parameter_count=1344,sample_count=len(samples),gradient_sample_rank_limit=len(samples),raw_gradient_spectrum=spectrum(G@G.T/len(G)),normalized_gradient_spectrum=spectrum(cosines/len(G)),centered_seven_feature_spectrum=spectrum(centered),mean_new_old_gradient_cosine=float(cosines[:12,12:].mean()),opposite_definition_pair_cosines=[float(cosines[i,i+1]) for i in (0,2,4,6)],records=records,seconds=round(time.monotonic()-started,1),frozen_rules_unchanged=guard.verify(),checkpoint_written=False,scope='Small local sample for this projection only; ranks do not measure whole TSI capacity',sources=['https://github.com/sophieblock/qrc/blob/main/DQFIM_gate.py','https://www.academia.edu/3064-979X/3/3/10.20935/AcadQuant8415'])
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k not in ('records','sources')}),flush=True)
