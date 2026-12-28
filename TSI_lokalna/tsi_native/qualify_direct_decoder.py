from pathlib import Path
import json,sys,hashlib,re,time
import torch
from tokenizers import Tokenizer
W=Path(__file__).resolve().parent
sys.path.append((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from native_generator import Generator
from cross_attention_decoder import CrossAttentionDecoder
from direct_decoder_runtime import DirectDecoderRuntime
from fact_answer_rubric import correct_answer
torch.set_num_threads(1)
R=W/'direct-cross-decoder-20261023-v2'
report=json.loads((R/'report.json').read_text(encoding='utf-8'))
cp=torch.load(R/'candidate.pt',weights_only=True,map_location='cpu')
source_path=W/'joint-rehearsal-protected-v1/candidate.pt'
native_path=W/'relational-binding-20261023-v3/candidate.pt'
assert hashlib.sha256(source_path.read_bytes()).hexdigest()==cp['source_checkpoint_sha256']
assert hashlib.sha256(native_path.read_bytes()).hexdigest()==cp['native_parent_sha256']
source=restore_joint(torch.load(source_path,weights_only=True,map_location='cpu')).eval()
decoder=CrossAttentionDecoder(context_width=cp['cross_attention_context_width'],**cp['generator_config']);decoder.load_state_dict(cp['generator_weights']);decoder.eval()
native_cp=torch.load(native_path,weights_only=True,map_location='cpu')
parent=Generator(**native_cp['config']);parent.load_state_dict(native_cp['weights']);parent.eval()
tok=Tokenizer.from_str(cp['tokenizer_json'])
runtime=DirectDecoderRuntime(source,decoder,tok)
bos,user,assistant,eos=[tok.token_to_id(x) for x in ['[BOS]','[USER]','[ASSISTANT]','[EOS]']]
@torch.inference_mode()
def before(prompt):
    ids=[bos,user]+tok.encode(prompt).ids+[assistant];result=[];ended=False
    for _ in range(min(160,parent.config['context']-len(ids))):
        token=int(parent(torch.tensor([ids]))[0,-1].argmax())
        if token==eos:ended=True;break
        ids.append(token);result.append(token)
    return tok.decode(result),ended
rows=json.loads((W/'relational-binding-20261023-v3/evaluation-235.json').read_text(encoding='utf-8'))['outputs']
outputs=[]
for index,row in enumerate(rows,1):
    if row['kind']=='color':
        owners=re.findall(r'(?:plecak|plecaka)\s+([A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż]+)',row['prompt'])
        if not owners:raise ValueError('Historical example requires an explicit owner annotation')
        gold=f"Plecak {owners[-1]} jest {row['value']}."
    else:gold=f"Spotkanie jest o {row['value']}."
    target={'prompt':row['prompt'],'answer':gold}
    initial,ended=before(row['prompt']);now=runtime.answer(row['prompt'])
    outputs.append({**target,'before':initial,'after':now['text'],'before_correct':correct_answer(target,initial,ended),'after_correct':correct_answer(target,now['text'],now['ended_with_eos'])})
    (R/'historical-facts-partial.json').write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'phase':'historical_facts','completed':index,'total':len(rows)}),flush=True)
changes=[r for r in outputs if r['before_correct']!=r['after_correct']]
counts=[0,0]
def count(i):
    def hook(*args):counts[i]+=1
    return hook
hooks=[core.base.embedding.register_forward_pre_hook(count(i)) for i,core in enumerate(source.cores)]
probe=runtime.answer(rows[0]['prompt'])
for h in hooks:h.remove()
assert counts==[1,1],counts
known=json.loads((R/'dataset.json').read_text(encoding='utf-8'))['known_failures_used_as_training']
ablation=[]
for row in known:
    actual=runtime.answer(row['prompt']);without=runtime.answer(row['prompt'],ablate_memory=True)
    ablation.append({'prompt':row['prompt'],'with_encoders':actual['text'],'without_encoder_values':without['text'],'changed':actual['text']!=without['text']})
delta=sum(float((cp['generator_weights'][k]-v).double().square().sum()) for k,v in native_cp['weights'].items())**.5
qualification={'historical_before':sum(r['before_correct'] for r in outputs),'historical_after':sum(r['after_correct'] for r in outputs),'historical_total':len(outputs),'previously_correct_lost':sum(r['before_correct'] and not r['after_correct'] for r in outputs),'changes':changes,'encoder_calls_per_answer':counts,'standalone_adapter':False,'decoder_base_weight_l2_change':delta,'cross_attention_gates':decoder.cross_gate.detach().tolist(),'encoder_memory_changed_answers':sum(r['changed'] for r in ablation),'memory_ablation_examples':len(ablation),'memory_ablation':ablation,'training_before':report['before'],'training_after':report['after'],'selected_step':cp['selected_step'],'source_checkpoint_unchanged':True,'deployed':False,'scope':'Historical 36-case fact regression and a six-case encoder-memory ablation. Historical examples overlap prior teaching and are not fresh generalization tests.'}
(R/'qualification.json').write_text(json.dumps(qualification,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in qualification.items() if k not in ['changes','memory_ablation']},ensure_ascii=False),flush=True)
