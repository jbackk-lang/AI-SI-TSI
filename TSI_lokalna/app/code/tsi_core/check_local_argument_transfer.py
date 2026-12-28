from pathlib import Path
import torch,json,hashlib
from system import TSISystem
from word_local_argument_residual import WordLocalArgumentResidual
ROOT=Path(__file__).parent;torch.set_num_threads(1);torch.manual_seed(384719265);OUT=ROOT.parents[1]/'outputs/TSI_ARGUMENTY_LOKALNE_TRANSFER.json';STORE=ROOT/'artifacts/local_argument_transfer'
if OUT.exists() or STORE.exists():raise RuntimeError('Completed transfer exists')
source=ROOT/'artifacts/best/word_operator_control_50.pt';cp=torch.load(source,weights_only=True);teacher=TSISystem(source).language;model=WordLocalArgumentResidual(teacher.memory);model.load_lexical_source(cp['weights'])
for n,p in model.named_parameters():p.requires_grad_(n.startswith('local_argument_score.'))
cache=torch.load(ROOT/'artifacts/body_linear_probe/training_cache.pt',weights_only=True);rows=[r for r,rg in zip(cache['rows'],cache['row_ranges']) if rg[2]=='train'][:126];maxdiff=0
with torch.no_grad():
 for start in range(0,len(rows),32):
  texts=[r['text'] for r in rows[start:start+32]];o,p,t=teacher(texts);a,b,u=model(texts);maxdiff=max(maxdiff,float((o-a).abs().max()),float((p-b).abs().max()));assert t==u
assert maxdiff==0
batch=rows[:32];_,p,t=model([r['text'] for r in batch]);losses=[]
for j,r in enumerate(batch):
 n=1 if r['operator'] in [0,6] else 2;gold=[r['text'][a:b+1] for a,b in [r['spans'][:2],r['spans'][2:]]][:n]
 for slot,name in enumerate(gold):
  ids=[k for k,word in enumerate(t[j]) if word[0]==name];losses.append(-p[j,slot].log_softmax(-1)[ids].logsumexp(0))
loss=torch.stack(losses).mean();loss.backward();grad=float(model.local_argument_score.weight.grad.norm());assert grad>0 and torch.isfinite(model.local_argument_score.weight.grad).all();STORE.mkdir();torch.save(dict(model_kind='word_local_argument_residual',weights=model.trainable_state(),base_path=cp['base_path'],base_sha=cp['base_sha'],source=str(source),source_sha=hashlib.sha256(source.read_bytes()).hexdigest(),torch_rng=torch.get_rng_state(),optimizer_initialization='None; initial transfer only'),STORE/'initial.pt')
report=dict(scope='INITIAL function-preserving transfer only, not learned improvement. New shared96->1 zero-weight token salience on existing frozen lexical wordvectors, added IDENTICALLY to both argument slot logits. No slot-specific lexical bias; old contextual heads retain role distinction. No semantic dictionary/solver. All existing weights frozen; no training updates. Explicitclass required SYSTEM lacks thiskind.',n=len(rows),max_initial_logit_diff=maxdiff,additional_parameters=96,gradient_norm=grad,source_sha=hashlib.sha256(source.read_bytes()).hexdigest());OUT.write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
