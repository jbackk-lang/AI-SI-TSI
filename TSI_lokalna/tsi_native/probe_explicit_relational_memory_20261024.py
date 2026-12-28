"""Use parser-produced user facts as explicit query evidence, without training."""
import json,torch
from unified_conversation_runtime import W,load_variant
from unified_conversation import fresh_state
torch.set_num_threads(1)
R=W/'language-foundation-20261024-v1/history-dependent-1'
parsed=json.loads((R/'meaning-probe.json').read_text(encoding='utf-8'))
dialogues=json.loads((R/'dialogues-before.json').read_text(encoding='utf-8'))['rows']
model,record=load_variant(run='language-foundation-20261024-v1/current-query-memory-1');rows=[]
for index,case in enumerate(('bag-blue','bag-red')):
 source=parsed[index]['source'];analysis=parsed[index]['analysis'];assert analysis['complete']
 baseline=next(r for r in dialogues if r['model']=='after' and r['case']==case)
 state=fresh_state();state['turns']=[dict(user=source,assistant=baseline['turns'][0]['answer'])]
 state['relational']=analysis['frames'];state['entity_context']=analysis['entity_context']
 response,_=model.reply(baseline['turns'][-1]['user'],state,max_new_tokens=64)
 row=dict(case=case,source=source,question=baseline['turns'][-1]['user'],
          before=baseline['turns'][-1]['answer'],with_explicit_parsed_facts=response['answer'],
          frames_from_existing_parser=True,response=response)
 rows.append(row);print(json.dumps({k:v for k,v in row.items() if k!='response'},ensure_ascii=False),flush=True)
(R/'explicit-relational-memory-probe.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
