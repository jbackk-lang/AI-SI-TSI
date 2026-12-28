from pathlib import Path
import torch,json,hashlib
from system import TSISystem
from word_endpoint_readout import WordEndpointReadout
from word_language import tokenize
ROOT=Path(__file__).parent;torch.set_num_threads(1);STORE=ROOT/'artifacts/endpoint_readout_comparison';OUT=ROOT.parents[1]/'outputs/TSI_OPERATOR_ODCZYT_GRADIENT_DIAGNOZA.json'
if OUT.exists():raise RuntimeError('Completed report exists')
schedule=torch.load(STORE/'schedule.pt',weights_only=True);source=ROOT/'artifacts/best/word_operator_control_50.pt';system=TSISystem(source)
# Use actual saved TRAIN update inputs, balanced original replay and footer modes.
batch=torch.load(STORE/'endpoint/step_25.pt',weights_only=True)['last_batch'];texts=[r['text'] for r in batch];gold=torch.tensor([r['operator'] for r in batch]);teacher=system.language
with torch.no_grad():old,_,_=teacher(texts);mask=old.argmax(-1)==gold
checks={}
for label,path in [('initial',ROOT/'artifacts/endpoint_readout_transfer/initial.pt'),('final50',STORE/'endpoint/step_50.pt')]:
 cp=torch.load(path,weights_only=True);model=WordEndpointReadout(system.language.memory);model.load_trainable_state(cp['weights']);model.eval()
 for n,p in model.named_parameters():p.requires_grad_(n.startswith('endpoint_'))
 before={n:p.detach().clone() for n,p in model.named_parameters()};o,_,t=model(texts);loss=torch.nn.functional.cross_entropy(o,gold)+.2*torch.nn.functional.kl_div(o[mask].log_softmax(-1),old[mask].softmax(-1),reduction='batchmean');loss.backward()
 gradients={n:float(p.grad.norm()) if p.grad is not None else None for n,p in model.named_parameters() if n.startswith('endpoint_')};model.zero_grad()
 # Direct endpoint supervision gradient measured diagnostically, NEVER applied.
 o,_,t=model(texts);h=model.context_states['sequence'];logits=model.endpoint_score(h[:,:,:64]).squeeze(-1);valid=torch.arange(h.shape[1])[None,:]<torch.tensor([len(x) for x in t])[:,None];logits=logits.masked_fill(~valid,-1e4)
 targets=[];eligible=[]
 for j,r in enumerate(batch):
  if r.get('variant') in ['neutral','name']:
   suffix=' Dopisek: ';pos=r['text'].rfind(suffix);original=r['text'][:pos];targets.append(len(tokenize(original))-1);eligible.append(j)
 target=torch.tensor(targets);indices=torch.tensor(eligible);endpointloss=torch.nn.functional.cross_entropy(logits[indices],target);endpointloss.backward();direct={n:float(p.grad.norm()) if p.grad is not None else None for n,p in model.named_parameters() if n.startswith('endpoint_')}
 probability=logits[indices].softmax(-1);rank=(logits[indices]>logits[indices].gather(1,target[:,None])).sum(-1)+1
 assert all(p.grad is None or torch.isfinite(p.grad).all() for p in model.parameters());assert all(torch.equal(p.detach(),before[n]) for n,p in model.named_parameters())
 checks[label]=dict(n=len(batch),footer_rows=len(eligible),operator_objective=float(loss.detach()),operator_gradients=gradients,direct_endpoint_objective=float(endpointloss.detach()),direct_endpoint_gradients=direct,endpoint_rank1=int((rank==1).sum()),mean_endpoint_rank=float(rank.float().mean()),mean_endpoint_probability=float(probability.gather(1,target[:,None]).mean()),mix=float(model.endpoint_mix.detach()),score_bias_cancels_under_softmax=True)
OUT.write_text(json.dumps(dict(scope='READONLY gradient audit on actual TRAIN batch25. No optimizer/update. Direct endpoint gold derived ONLY from TRAIN-rendered suffix for diagnostic gradient, not provided at inference. Not a learned endpoint performance claim.',checks=checks,all_weights_bitwise_unchanged=True),indent=2),encoding='utf-8');print(json.dumps(checks),flush=True)
