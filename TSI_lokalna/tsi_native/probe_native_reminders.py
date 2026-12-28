"""Measure literal neural answers with rule reminders before updating weights."""
from pathlib import Path
import json,hashlib
import torch
from tokenizers import Tokenizer
from research_model_runtime import restore_joint,CrossAttentionDecoder,DirectDecoderRuntime,LogicWeightGuard
from verified_gate_runtime import hinted_prompt
from logical_rehearsal_cases import grade
W=Path(__file__).resolve().parent;R=W/'native-reminder-20261023-v1'
R.mkdir(exist_ok=True);assert not (R/'before.json').exists()
path=W/'native-capacity-rehearsal-20261023-v1/snapshot-10.pt'
torch.set_num_threads(1)
cp=torch.load(path,weights_only=True,map_location='cpu')
source=restore_joint(cp['encoder_checkpoint']).eval();guard=LogicWeightGuard(source)
decoder=CrossAttentionDecoder(context_width=cp['cross_attention_context_width'],**cp['generator_config'])
decoder.load_state_dict(cp['generator_weights']);decoder.eval()
runtime=DirectDecoderRuntime(source,decoder,Tokenizer.from_str(cp['tokenizer_json']))
rows=json.loads((W/'native-capacity-rehearsal-20261023-v1/protected-10.json').read_text(encoding='utf-8'))
failed=[r for r in rows if not r['correct']];assert len(failed)==9
records=[]
for i,r in enumerate(failed,1):
    if r['kind']=='gate':
        prompt=hinted_prompt(r['prompt'],r['reference'])
    else:
        role=r['frame']['query']['kind']
        prompt=r['prompt']+'\nPrzypomnienie: pytanie dotyczy '+('aktualnej godziny, po zmianie terminu.' if role=='current_time' else 'poprzedniej godziny, sprzed zmiany terminu.')
    answer=runtime.answer(prompt,gate_reference=r.get('reference'),max_new_tokens=8 if r['kind']=='gate' else 48)
    records.append({**r,'hinted_prompt':prompt,'unhinted_generated':r['generated'],
        'generated':answer['text'],'ended_with_eos':answer['ended_with_eos'],
        'hinted_correct':bool(grade(r,answer['text'],answer['ended_with_eos'])),
        'role_supplied_by_teacher':r['kind']!='gate'})
    print(json.dumps(dict(done=i,total=9),ensure_ascii=False),flush=True)
result=dict(checkpoint_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),before_correct=0,
    hinted_correct=sum(r['hinted_correct'] for r in records),total=9,weights_updated=False,records=records,
    note='Hints explain the operator or supply the requested temporal role, without supplying the hour. Logical reference remains in encoder source as before.')
(R/'before.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in result.items() if k!='records'},ensure_ascii=False))
