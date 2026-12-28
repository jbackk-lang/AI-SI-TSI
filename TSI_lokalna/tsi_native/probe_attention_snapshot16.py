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
R=W/'reference-attention-rehearsal-20261023-v1'
cp=torch.load(R/'snapshot-16.pt',weights_only=True,map_location='cpu')
source=restore_joint(cp['encoder_checkpoint']).eval(); guard=LogicWeightGuard(source)
decoder=CrossAttentionDecoder(context_width=cp['cross_attention_context_width'],**cp['generator_config'])
decoder.load_state_dict(cp['generator_weights']);decoder.eval()
runtime=DirectDecoderRuntime(source,decoder,Tokenizer.from_str(cp['tokenizer_json']))
records=[]
for state in ('T','F','U'):
    ref={'gate':'BUF','operands':[state,None],'source_id':2}
    question='Moja poprzednia odpowiedź: T. Zweryfikuj ją ze źródłem i podaj poprawny wynik T, F albo U.'
    answer=runtime.answer(hinted_prompt(question,ref),gate_reference=ref,max_new_tokens=8)
    records.append({'reference_value':state,'generated':answer['text'],'ended_with_eos':answer['ended_with_eos'],
                   'correct':bool(grade({'kind':'gate','answer':state},answer['text'],answer['ended_with_eos']))})
result={'snapshot':16,'sha256':hashlib.sha256((R/'snapshot-16.pt').read_bytes()).hexdigest(),
        'same_question_all_trials':True,'written_hint_present':True,'reference_changes_only_encoder_input':True,
        'records':records,'frozen_rules_unchanged':guard.verify()}
(R/'snapshot-16-reference-probe.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
