from pathlib import Path
import sys,json,torch,hashlib
from tokenizers import Tokenizer
W=Path(__file__).resolve().parent
sys.path.append((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from cross_attention_decoder import CrossAttentionDecoder
from direct_decoder_runtime import DirectDecoderRuntime
from logic_weight_guard import LogicWeightGuard
from logical_rehearsal_cases import grade
from verified_gate_runtime import hinted_prompt

torch.set_num_threads(1)
R=W/'balanced-time-consolidation-20261023-v1'
cp=torch.load(R/'snapshot-2.pt',weights_only=True,map_location='cpu')
source=restore_joint(cp['encoder_checkpoint']).eval(); guard=LogicWeightGuard(source)
decoder=CrossAttentionDecoder(context_width=cp['cross_attention_context_width'],**cp['generator_config'])
decoder.load_state_dict(cp['generator_weights']);decoder.eval()
runtime=DirectDecoderRuntime(source,decoder,Tokenizer.from_str(cp['tokenizer_json']))
from time_hint_curriculum import build
curriculum=build();records=[]
for row in curriculum['batches'][0]+curriculum['batches'][1]:
    answer=runtime.answer(row['prompt'],max_new_tokens=32)
    records.append({'prompt':row['prompt'],'expected':row['answer'],'hint':row['hint'],'role':row['role'],
                    'generated':answer['text'],'ended_with_eos':answer['ended_with_eos'],
                    'correct':bool(grade(row,answer['text'],answer['ended_with_eos']))})
result={'snapshot':2,'records':records,'correct':sum(r['correct'] for r in records),'total':len(records),
        'frozen_rules_unchanged':guard.verify(),'scope':'Known matched teaching pair, both temporal roles, with and without hints; not held-out generalization.'}
(R/'snapshot-2-time-probe.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
