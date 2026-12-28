"""Same checkpoints and inputs: distinguish model EOS from configured limits."""
import json,torch
from unified_conversation_runtime import load_variant,W
from unified_conversation import fresh_state,prompt_for
torch.set_num_threads(1)
variant,record=load_variant();runtime=variant.runtime
R=W/'sentence-endings-20261024-v1';rows=[]
for text in ['Cześć, jak się masz?','Dr. Jan przesunął spotkanie z godz. 10 na godz. 12. O której jest spotkanie?']:
    outputs={}
    for budget in [8,72,160]:
        output=runtime.answer(text,max_new_tokens=budget,trace_tokens=True)
        outputs[str(budget)]=output
        print(json.dumps(dict(input=text,budget=budget,answer=output['text'],termination=output['termination']),ensure_ascii=False),flush=True)
    rows.append(dict(input=text,outputs=outputs,
        same_72_and_160=outputs['72']['token_trace']['ids']==outputs['160']['token_trace']['ids'],
        same_stop_72_and_160=outputs['72']['termination']['reason']==outputs['160']['termination']['reason']))
report=dict(rows=rows,context_tokens=runtime.decoder.config['context'],old_comparison_budget=72,
            new_variant_default_budget=160,live_default_application_unchanged=True,
            fixed_inputs_and_checkpoint=True,provenance=record)
(R/'budget-comparison.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(identical_72_160=sum(r['same_72_and_160'] for r in rows),total=len(rows))),flush=True)
