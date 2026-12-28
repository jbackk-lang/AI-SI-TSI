from pathlib import Path
import torch,json,hashlib
from system import TSISystem
from word_endpoint_readout import WordEndpointReadout
ROOT=Path(__file__).parent;torch.set_num_threads(1);torch.manual_seed(8531924);store=ROOT/'artifacts/endpoint_readout_transfer';out=ROOT.parents[1]/'outputs/TSI_OPERATOR_ODCZYT_TRANSFER.json'
if store.exists() or out.exists():raise RuntimeError('Existing transfer, do not overwrite')
source=ROOT/'artifacts/best/word_operator_control_50.pt';cp=torch.load(source,weights_only=True);system=TSISystem(source);model=WordEndpointReadout(system.language.memory);model.load_lexical_source(cp['weights'])
for name,p in model.named_parameters():p.requires_grad_(name.startswith('endpoint_'))
rows=torch.load(ROOT/'artifacts/projected_selector_retention_repair/schedule_cache.pt',weights_only=True)['rows'][:126];texts=[r['text'] for r in rows];diff=0.
with torch.no_grad():
 for start in range(0,len(texts),32):
  a,b,t=system.language(texts[start:start+32]);c,d,u=model(texts[start:start+32]);assert t==u;diff=max(diff,float((a-c).abs().max()),float((b-d).abs().max()))
assert diff==0
op,_,_=model(texts[:32]);loss=torch.nn.functional.cross_entropy(op,torch.tensor([r['operator'] for r in rows[:32]]));loss.backward();grad=float(model.endpoint_mix.grad.abs());assert grad>0 and torch.isfinite(model.endpoint_mix.grad);assert all(p.grad is None or torch.isfinite(p.grad).all() for p in model.parameters())
store.mkdir();torch.save(dict(model_kind='word_endpoint_readout',weights=model.trainable_state(),base_path=cp['base_path'],base_sha=cp['base_sha'],source=str(source),source_sha=hashlib.sha256(source.read_bytes()).hexdigest(),torch_rng=torch.get_rng_state(),optimizer_initialization='None, transfer only'),store/'initial.pt')
report=dict(scope='Function-preserving initial transfer ONLY, no training/improvement. Soft attention on forward recurrent states changes ONLY native operator readout through zero-initialized learned scalar. All existing weights frozen. No gold boundary/word rules at inference. Arguments unchanged; not a complete fix. SYSTEM does not yet dispatch this model kind: load class explicitly until support added.',n=len(texts),max_logit_diff=diff,additional_parameters=sum(p.numel() for n,p in model.named_parameters() if n.startswith('endpoint_')),mix_gradient=grad,source=str(source),source_sha=hashlib.sha256(source.read_bytes()).hexdigest());out.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
