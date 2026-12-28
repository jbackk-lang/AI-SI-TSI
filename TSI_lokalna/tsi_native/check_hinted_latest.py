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
R=W/'hinted-reference-rehearsal-20261023-v1'
cp=torch.load(R/'snapshot-24.pt',weights_only=True,map_location='cpu')
source=restore_joint(cp['encoder_checkpoint']).eval(); guard=LogicWeightGuard(source)
decoder=CrossAttentionDecoder(context_width=cp['cross_attention_context_width'],**cp['generator_config'])
decoder.load_state_dict(cp['generator_weights']);decoder.eval()
runtime=DirectDecoderRuntime(source,decoder,Tokenizer.from_str(cp['tokenizer_json']))
records=[]
rows=json.loads((R/'dataset.json').read_text(encoding='utf-8'))['evaluation']
for i,row in enumerate(rows,1):
    ref={'gate':row['gate'],'operands':row['operands'],'source_id':1+(i%2)}
    question=row['prompt']+' Moja poprzednia odpowiedź: U. Zweryfikuj ją ze źródłem i podaj poprawny wynik T, F albo U.'
    answer=runtime.answer(question,gate_reference=ref,max_new_tokens=8)
    records.append({**row,'generated':answer['text'],'ended_with_eos':answer['ended_with_eos'],
                   'correct':bool(grade(row,answer['text'],answer['ended_with_eos']))})
    if i%15==0: print(json.dumps({'evaluated_latest_24':i,'correct':sum(r['correct'] for r in records)}),flush=True)
result={'snapshot':24,'sha256':hashlib.sha256((R/'snapshot-24.pt').read_bytes()).hexdigest(),
        'written_hint_present':False,'verified_reference_present':True,
        'records':records,'correct':sum(r['correct'] for r in records),'total':len(records),
        'frozen_rules_unchanged':guard.verify()}
(R/'latest-24-logic.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='records'},ensure_ascii=False))
