"""Read-only audit: native ancestor, first encoder integration, current model."""
import gc, hashlib, json, time
from pathlib import Path
import torch
from tokenizers import Tokenizer
from research_model_runtime import _restore_raw
from joint_core import restore_joint
from native_generator import Generator
from cross_attention_decoder import CrossAttentionDecoder
from direct_decoder_runtime import DirectDecoderRuntime
from logic_weight_guard import LogicWeightGuard

W=Path(__file__).resolve().parent
R=W/'early-generator-audit-20261026-v1'
R.mkdir(exist_ok=True)
assert not (R/'result.json').exists(), 'Preserve completed audit'
torch.set_num_threads(2)
questions=[
 ('greeting','Cześć!'),
 ('writing','Chcę napisać opowieść o zagubionym psie. Od czego zacząć?'),
 ('explanation','Co rozumiesz przez programowanie?'),
 ('known_fact','Ola ma niebieski plecak. Jakiego koloru jest plecak Oli?'),
 ('changed_fact','Ola ma czerwony plecak. Jakiego koloru jest plecak Oli?'),
 ('changed_role','Ola ma czerwony plecak, a Jan niebieski. Jakiego koloru jest plecak Oli?'),
 ('missing_fact','Ola ma plecak. Jakiego koloru jest plecak Oli?'),
 ('current_time','Spotkanie było o 8. Zmiana: spotkanie będzie o 15. O której jest teraz spotkanie?'),
]
models=[
 ('native_before_cross_attention','relational-binding-20261023-v3/candidate.pt'),
 ('first_cross_attention','direct-cross-decoder-20261023-v1/candidate.pt'),
 ('before_capacity_expansion','balanced-time-consolidation-20261023-v1/candidate.pt'),
 ('latest_language','joint-dialogue-training-20261026-language-v4/candidate.pt'),
]
outputs=[];metadata=[]
for label,relative in models:
 path=W/relative; cp=torch.load(path,map_location='cpu',weights_only=True)
 guard=None
 if label=='native_before_cross_attention':
  decoder=Generator(**cp['config']);decoder.load_state_dict(cp['weights']);decoder.eval()
  tok=Tokenizer.from_str(cp['tokenizer_json']);runtime=None
 elif cp['format']=='tsi_direct_cross_decoder_v1':
  srcpath=W/'joint-rehearsal-protected-v1/candidate.pt'
  assert hashlib.sha256(srcpath.read_bytes()).hexdigest()==cp['source_checkpoint_sha256']
  source=restore_joint(torch.load(srcpath,map_location='cpu',weights_only=True)).eval()
  guard=LogicWeightGuard(source)
  decoder=CrossAttentionDecoder(context_width=cp['cross_attention_context_width'],**cp['generator_config'])
  decoder.load_state_dict(cp['generator_weights']);decoder.eval()
  tok=Tokenizer.from_str(cp['tokenizer_json']);runtime=DirectDecoderRuntime(source,decoder,tok)
 else:
  runtime,guard=_restore_raw(cp);decoder=runtime.decoder;tok=runtime.tokenizer
 decoder.requires_grad_(False)
 if runtime:runtime.encoders.eval().requires_grad_(False)
 metadata.append(dict(model=label,checkpoint=relative,format=cp.get('format'),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),generator_config=decoder.config))
 for case,q in questions:
  for mode in (['raw'] if runtime is None else ['raw','zero_encoder_memory']):
   start=time.perf_counter()
   if runtime:
    a=runtime.answer(q,max_new_tokens=48,ablate_memory=mode=='zero_encoder_memory',evidence_scope=False)
    answer=a['text'];termination=a['termination']
   else:
    ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(q).ids+[tok.token_to_id('[ASSISTANT]')]
    out=[];eos=tok.token_to_id('[EOS]');ended=False
    with torch.inference_mode():
     for _ in range(48):
      if len(ids)>=decoder.config['context']:break
      t=int(decoder(torch.tensor([ids]))[0,-1].argmax())
      if t==eos:ended=True;break
      ids.append(t);out.append(t)
    answer=tok.decode(out);termination=dict(reason='model_eos' if ended else 'budget_or_context',generated_tokens=len(out))
   row=dict(model=label,case=case,mode=mode,question=q,answer=answer,termination=termination,seconds=time.perf_counter()-start)
   outputs.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
   (R/'outputs.json').write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
 if guard:assert guard.verify()
 del cp,decoder,runtime,guard;gc.collect()
result=dict(models=metadata,outputs=len(outputs),weights_changed=False,production_changed=False,handlers_used=False,zero_memory_is_ablation_not_historical_architecture=True)
(R/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False),flush=True)
