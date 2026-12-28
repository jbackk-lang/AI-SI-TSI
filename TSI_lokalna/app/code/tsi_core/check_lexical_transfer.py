from pathlib import Path
import torch,json
from system import TSISystem
from word_lexical_attention import WordLexicalAttention
from torch.nn import functional as F
ROOT=Path(__file__).parent;torch.set_num_threads(1);torch.manual_seed(746192)
source=ROOT/'artifacts/word_frame_curriculum/balanced_frames/step_1900.pt';system=TSISystem(source);cp=torch.load(source,weights_only=True,map_location='cpu')
model=WordLexicalAttention(system.memory.model if hasattr(system,'memory') else system.language.memory);model.load_attention_source(cp['weights'])
rows=json.loads((ROOT/'artifacts/frame_curriculum_validation_frozen.json').read_text(encoding='utf-8'));maxdiff=0.
with torch.no_grad():
 for start in range(0,len(rows),64):
  text=[x['instruction'] for x in rows[start:start+64]];a,b,_=system.language(text);c,d,_=model(text);maxdiff=max(maxdiff,float((a-c).abs().max()),float((b-d).abs().max()))
assert maxdiff==0
batch=torch.load(ROOT/'artifacts/word_frame_curriculum/balanced_frames/step_1802.pt',weights_only=True,map_location='cpu')['last_batch'];model.zero_grad();o,p,t=model([x['text'] for x in batch]);loss=F.cross_entropy(o,torch.tensor([x['operator'] for x in batch]));loss.backward();assert all(x.grad is None or torch.isfinite(x.grad).all() for x in model.parameters());grad=float(model.lexical_projection.weight.grad.norm());assert grad>0
report={'scope':'Initial transfer and gradient check only, no optimization or evidence of improvement','rows':len(rows),'max_initial_logit_diff':maxdiff,'lexical_projection_grad_norm':grad,'additional_parameters':sum(x.numel() for n,x in model.named_parameters() if n.startswith('lexical_')),'source':str(source),'base_sha':cp['base_sha']}
store=ROOT/'artifacts/word_lexical_transfer';store.mkdir(exist_ok=True);torch.save(dict(weights=model.trainable_state(),model_kind='word_lexical_attention',base_path=cp['base_path'],base_sha=cp['base_sha'],source=str(source),torch_rng=torch.get_rng_state(),additional_parameters=report['additional_parameters']),store/'initial.pt')
(ROOT.parents[1]/'outputs/TSI_JEZYK_CECHY_SLOW_TRANSFER.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(report,flush=True)
