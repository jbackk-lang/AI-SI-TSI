from pathlib import Path
import torch,json
from tsi import TSI
from word_language import WordInstructionBridge
from word_attention import WordAttentionBridge
ROOT=Path(__file__).parent;torch.set_num_threads(1);cp=torch.load(ROOT/'artifacts/word_readout_comparison/frozen_context/step_1300.pt',weights_only=True);base=TSI(cp['base_path']);assert base.checkpoint_sha256==cp['base_sha'];old=WordInstructionBridge(base.model);old.load_trainable_state(cp['weights']);new=WordAttentionBridge(base.model);new.load_native_source(cp['weights']);old.eval();new.eval();rows=json.loads((ROOT/'artifacts/word_readout_validation_frozen.json').read_text(encoding='utf-8'));texts=[r['instruction'] for r in rows[::15]];maximum=0.;equal=True
with torch.no_grad():
 for begin in range(0,len(texts),32):
  a,p,_=old(texts[begin:begin+32]);b,q,_=new(texts[begin:begin+32]);maximum=max(maximum,float((a-b).abs().max()),float((p-q).abs().max()));equal &= torch.equal(a.argmax(-1),b.argmax(-1)) and torch.equal(p.argmax(-1),q.argmax(-1))
r=dict(cases=len(texts),maximum_logit_difference=maximum,all_operator_argument_predictions_preserved=equal,added_parameters=1032,scope='Zero residual initializes attention readout exactly to source; not training success');assert maximum<1e-5 and equal;(ROOT.parents[1]/'outputs/TSI_UWAGA_TRANSFER_POCZATKOWY.json').write_text(json.dumps(r,indent=2),encoding='utf-8');print(r,flush=True)
