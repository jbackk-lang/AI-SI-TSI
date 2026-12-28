"""Evaluate saved final replay against fresh time descriptions without hints."""
from pathlib import Path
import json,hashlib,torch
from tokenizers import Tokenizer
from research_model_runtime import restore_joint,CrossAttentionDecoder,DirectDecoderRuntime,LogicWeightGuard
from temporal_paraphrase_curriculum import build
from logical_rehearsal_cases import grade
W=Path(__file__).resolve().parent;R=W/'chronological-replay-20261023-v1'
report=json.loads((R/'report.json').read_text(encoding='utf-8'))
stage=report['checks'][-1]['stage'];p=R/f'stage-{stage}.pt'
target=R/'fresh-time-final.json';assert not target.exists()
torch.set_num_threads(1)
cp=torch.load(p,weights_only=True,map_location='cpu')
source=restore_joint(cp['encoder_checkpoint']).eval();guard=LogicWeightGuard(source)
assert guard.manifest()==cp['frozen_logic_policy']
dec=CrossAttentionDecoder(context_width=cp['cross_attention_context_width'],**cp['generator_config'])
dec.load_state_dict(cp['generator_weights']);dec.eval()
rt=DirectDecoderRuntime(source,dec,Tokenizer.from_str(cp['tokenizer_json']))
rows=[]
for i,r in enumerate(build()['test'],1):
    a=rt.answer(r['prompt'],max_new_tokens=48)
    rows.append({**r,'generated':a['text'],'ended_with_eos':a['ended_with_eos'],
        'correct':bool(grade(r,a['text'],a['ended_with_eos']))})
    print(f'Fresh time {i}/16',flush=True)
guard.verify()
result=dict(stage=stage,checkpoint_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
    correct=sum(r['correct'] for r in rows),total=len(rows),hints=False,reference=False,records=rows)
target.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='records'}))
