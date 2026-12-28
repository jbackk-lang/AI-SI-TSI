"""Isolate rollback of input weights while retaining the current decoder unchanged."""
from pathlib import Path
import json,copy,hashlib,time,torch
from tokenizers import Tokenizer
from research_model_runtime import restore_joint,CrossAttentionDecoder,DirectDecoderRuntime,LogicWeightGuard
from logical_rehearsal_cases import grade
W=Path(__file__).resolve().parent;R=W/'pre-logic-rollback-audit-20261024-v1'
torch.set_num_threads(1);started=time.monotonic()
def write(name,value):
    p=R/(name+'.tmp');p.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    for i in range(60):
        try:p.replace(R/name);return
        except PermissionError:
            if i==59:raise
            time.sleep(.05)
def progress(**v):
    v.update(seconds=round(time.monotonic()-started,1));write('status.json',v);print(json.dumps(v),flush=True)
m=json.loads((W/'MODEL_FOR_NEXT_TESTS.json').read_text(encoding='utf-8'))
current_path=W/m['latest_trained']['checkpoint'];cp=torch.load(current_path,weights_only=True,map_location='cpu')
assert hashlib.sha256(current_path.read_bytes()).hexdigest()==m['latest_trained']['sha256']
pre_path=W/'joint-rehearsal-protected-v1/candidate.pt';pre=torch.load(pre_path,weights_only=True,map_location='cpu')
assert pre['config']==cp['encoder_checkpoint']['config']
assert pre['tokenizer_json']==cp['encoder_checkpoint']['tokenizer_json']
source=restore_joint(pre).eval();guard=LogicWeightGuard(source)
decoder=CrossAttentionDecoder(context_width=cp['cross_attention_context_width'],**cp['generator_config'])
decoder.load_state_dict(cp['generator_weights']);decoder.eval()
rt=DirectDecoderRuntime(source,decoder,Tokenizer.from_str(cp['tokenizer_json']))
variant={**cp,'encoder_checkpoint':pre,'frozen_logic_policy':guard.manifest(),
    'rollback_source_checkpoint_sha256':hashlib.sha256(pre_path.read_bytes()).hexdigest(),
    'parent_checkpoint_sha256':m['latest_trained']['sha256']}
assert not (R/'source-rollback.pt').exists()
torch.save(variant,R/'source-rollback.pt')
progress(phase='ready',model='pre-logic encoders + unchanged current decoder')
base=W/'consolidation-20261024-v1'
sets={name:json.loads((base/filename).read_text(encoding='utf-8')) for name,filename in [
    ('protected','protected.json'),('logic','logic-8.json'),('hours','hours-8.json')]}
summary={}
for name,rows in sets.items():
    out=[]
    for i,r in enumerate(rows,1):
        a=rt.answer(r['prompt'],gate_reference=r.get('reference'),max_new_tokens=160 if r['kind']=='language' else (8 if r['kind']=='gate' else 48))
        out.append({**r,'generated':a['text'],'ended_with_eos':a['ended_with_eos'],
            'correct':bool(grade(r,a['text'],a['ended_with_eos']))})
        write(name+'.partial.json',out)
        if i%20==0:progress(phase=name,done=i,total=len(rows))
    write(name+'.json',out);summary[name]=dict(correct=sum(r['correct'] for r in out),total=len(out))
    if name=='protected':summary[name].update(original_48_correct=sum(r['correct'] for r in out[:48]),original_109_correct=sum(r['correct'] for r in out[:109]))
    if name=='logic':summary[name]['by_state']={s:dict(correct=sum(r['correct'] for r in out if r['answer']==s),total=sum(r['answer']==s for r in out)) for s in ('T','F','U')}
guard.verify()
result=dict(date='2026-10-24',summary=summary,parent_sha256=m['latest_trained']['sha256'],
    rollback_checkpoint_sha256=hashlib.sha256((R/'source-rollback.pt').read_bytes()).hexdigest(),
    decoder_weights_unchanged=True,source_format=pre['format'],registry_changed=False,application_deployed=False,
    scope='Source-weight rollback ablation, not a full historical runtime rollback. All responses generated directly, no solver or output substitution.')
write('report.json',result);progress(phase='completed',summary=summary)
