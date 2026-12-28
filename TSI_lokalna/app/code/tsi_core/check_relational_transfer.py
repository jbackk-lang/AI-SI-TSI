from pathlib import Path
import torch,json,hashlib
from system import TSISystem
from word_relational_residual import WordRelationalResidual
from semantic_pointer_training import semantic_pointer_loss
ROOT=Path(__file__).parent;torch.set_num_threads(1);torch.manual_seed(743819265);STORE=ROOT/'artifacts/relational_transfer';OUT=ROOT.parents[1]/'outputs/TSI_RELACJE_TRANSFER.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Completed transfer exists')
source=ROOT/'artifacts/best/word_operator_control_50.pt';cp=torch.load(source,weights_only=True);teacher=TSISystem(source).language;model=WordRelationalResidual(teacher.memory);model.load_lexical_source(cp['weights'])
for n,p in model.named_parameters():p.requires_grad_(n.startswith('relation_'))
rows=torch.load(ROOT/'artifacts/local_argument_comparison/schedule.pt',weights_only=True)['train_rows'][:126];initial={k:v.clone() for k,v in model.trainable_state().items()};diff={}
with torch.no_grad():
 for mode in [False,True]:
  model.relational_enabled=mode;maxdiff=0
  for start in range(0,len(rows),32):
   rr=rows[start:start+32];texts=[r['text'] for r in rr];a,b,t=teacher(texts);c,d,u=model(texts);assert t==u;maxdiff=max(maxdiff,float((a-c).abs().max()),float((b-d).abs().max()));assert torch.isfinite(c).all() and torch.isfinite(d).all()
  assert maxdiff==0;diff[str(mode)]=maxdiff
model.relational_enabled=True;batch=rows[:32];mask=torch.tensor([[True,r['operator'] not in [0,6]] for r in batch]);o,p,t=model([r['text'] for r in batch]);loss=torch.nn.functional.cross_entropy(o,torch.tensor([r['operator'] for r in batch]))+semantic_pointer_loss(p,t,batch,mask);loss.backward();heads={n:float(z.grad.norm()) for n,z in model.named_parameters() if n in ['relation_operator.weight','relation_arguments.weight']};assert all(v>0 for v in heads.values());assert all(z.grad is None or torch.isfinite(z.grad).all() for z in model.parameters())
# Diagnostic throwaway single finite head update, then gradient check; NOT retained as checkpoint.
with torch.no_grad():
 for n,z in model.named_parameters():
  if n in ['relation_operator.weight','relation_arguments.weight']:z.add_(z.grad,alpha=-.01)
model.zero_grad();o,p,t=model([r['text'] for r in batch]);loss2=torch.nn.functional.cross_entropy(o,torch.tensor([r['operator'] for r in batch]))+semantic_pointer_loss(p,t,batch,mask);loss2.backward();encodergrad=float(model.relation_project.weight.grad.norm());assert encodergrad>0 and all(z.grad is None or torch.isfinite(z.grad).all() for z in model.parameters());model.load_trainable_state(initial);assert all(torch.equal(v,initial[k]) for k,v in model.trainable_state().items());model.zero_grad();STORE.mkdir();torch.save(dict(model_kind='word_relational_residual',weights=model.trainable_state(),base_path=cp['base_path'],base_sha=cp['base_sha'],source=str(source),source_sha=hashlib.sha256(source.read_bytes()).hexdigest(),torch_rng=torch.get_rng_state(),relational_enabled=True,optimizer_initialization='None; transfer only; diagnostic update discarded'),STORE/'initial.pt')
report=dict(scope='INITIAL function preserving transfer +finite gradient checks ONLY. All source weights frozen; new full-text selfattention relative-position language encoder vs attention-disabled token-local ablation. No semanticrules/goldboundary/truthsolver at inference. Zero outputheads preserve bothoperator/args. Diagnostic headupdate fullydiscarded, initialweights saved. No training improvement claim. Explicitclass required SYSTEM lacksmodelkind.',new_parameters=sum(z.numel() for n,z in model.named_parameters() if n.startswith('relation_')),initial_maxdiff=diff,head_gradients=heads,encoder_gradient_after_discarded_head_update=encodergrad,source_sha=hashlib.sha256(source.read_bytes()).hexdigest());OUT.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
