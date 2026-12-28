"""New wording/number split, fixed before the current training experiment."""
from pathlib import Path
import json,sys,hashlib,time
import torch
from tokenizers import Tokenizer
from research_model_runtime import load_research_runtime,restore_joint,CrossAttentionDecoder,DirectDecoderRuntime,LogicWeightGuard
from temporal_paraphrase_curriculum import build
from logical_rehearsal_cases import grade
W=Path(__file__).resolve().parent
R=W/'native-state-repair-balanced-20261023-v2'
which=sys.argv[1]
assert which in ('parent','trained')
target=R/f'fresh-time-{which}.json'
assert not target.exists(),'Preserve prior evaluation'
torch.set_num_threads(1)
if which=='parent':
    rt,guard,info=load_research_runtime('accepted')
    assert info['loaded_sha256']=='abf9fdcfca34e146372a1afc567bf08e3628e8a94e173e462db2689ef07400c7'
else:
    path=R/'snapshot-8.pt'
    cp=torch.load(path,weights_only=True,map_location='cpu')
    source=restore_joint(cp['encoder_checkpoint']).eval();guard=LogicWeightGuard(source)
    assert guard.manifest()==cp['frozen_logic_policy']
    dec=CrossAttentionDecoder(context_width=cp['cross_attention_context_width'],**cp['generator_config'])
    dec.load_state_dict(cp['generator_weights']);dec.eval()
    rt=DirectDecoderRuntime(source,dec,Tokenizer.from_str(cp['tokenizer_json']))
    info={'loaded_sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
out=[];started=time.monotonic()
for i,row in enumerate(build()['test'],1):
    a=rt.answer(row['prompt'],max_new_tokens=48)
    out.append({**row,'generated':a['text'],'ended_with_eos':a['ended_with_eos'],
                'correct':bool(grade(row,a['text'],a['ended_with_eos']))})
    print(json.dumps(dict(which=which,done=i,total=16),ensure_ascii=False),flush=True)
guard.verify()
result=dict(checkpoint_sha256=info['loaded_sha256'],correct=sum(r['correct'] for r in out),total=16,
            records=out,seconds=round(time.monotonic()-started,1),hints=False,reference=False,
            test_story_templates_and_questions_absent_from_training=True)
target.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='records'},ensure_ascii=False))
