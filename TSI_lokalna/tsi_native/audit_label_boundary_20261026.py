"""Locate unsupported T/F/U replies without updating weights."""
import gc,hashlib,json,torch
from pathlib import Path
from tokenizers import Tokenizer
from research_model_runtime import _restore_raw
from joint_core import restore_joint
from cross_attention_decoder import CrossAttentionDecoder
from direct_decoder_runtime import DirectDecoderRuntime
W=Path(__file__).resolve().parent;R=W/'label-boundary-audit-20261026-v1';R.mkdir(exist_ok=True)
assert not (R/'result.json').exists()
torch.set_num_threads(2);out=[]
for folder in ['end-to-end-relations-adaptive-20261023-v1','frozen-reference-cycle-20261023-v1','hinted-reference-rehearsal-20261023-v1']:
 path=W/folder/'candidate.pt';cp=torch.load(path,map_location='cpu',weights_only=True)
 source=restore_joint(cp['encoder_checkpoint']).eval().requires_grad_(False)
 decoder=CrossAttentionDecoder(context_width=cp['cross_attention_context_width'],**cp['generator_config']);decoder.load_state_dict(cp['generator_weights']);decoder.eval().requires_grad_(False)
 rt=DirectDecoderRuntime(source,decoder,Tokenizer.from_str(cp['tokenizer_json']))
 for q in ['Cześć!','Chcę napisać opowieść o zagubionym psie. Od czego zacząć?','Ola ma czerwony plecak, a Jan niebieski. Jakiego koloru jest plecak Oli?']:
  a=rt.answer(q,max_new_tokens=48)
  row=dict(checkpoint=folder,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),question=q,answer=a['text'],termination=a['termination']);out.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
  (R/'outputs.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
 del rt,source,decoder,cp;gc.collect()
(R/'result.json').write_text(json.dumps(dict(outputs=len(out),weights_changed=False,production_changed=False)),encoding='utf-8')
