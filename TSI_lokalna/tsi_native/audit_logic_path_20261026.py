"""Check actual calls in the research generator, not just stored rule weights."""
import json
from pathlib import Path
from collections import Counter
import torch
from evidence_generator import load_evidence_generator, answer_source
from flexible_logic_curriculum import build_logic, correct_logic_row
from balanced_logic_training import balanced_pack, pack_quality

W=Path(__file__).resolve().parent
torch.set_num_threads(2)
run=W/'integrated-continuous-1793047647-5'
model,tok=load_evidence_generator(run/'latest-training.pt')
calls=Counter()
hooks=[]
for name,module in model.named_modules():
    if '.matrix_schema.' in name or 'logic_operator' in name:
        hooks.append(module.register_forward_hook(lambda m,a,o,name=name: calls.update([name])))
data=build_logic()
outputs=[]
for row in [r for r in data['dev'] if r['kind']=='gate' and ('gate-BUF-' in r['id'] or 'gate-NOT-' in r['id'])]:
    reply=answer_source(model,tok,row['context'],row['question'],max_tokens=12)
    outputs.append({**row,**reply,'correct':correct_logic_row(row,reply['text'],reply['termination'])})
for hook in hooks:hook.remove()
saved=json.loads((run/'latest-logic-dev.json').read_text(encoding='utf-8'))['outputs']
by_id={r['id']:r for r in saved}
pack=[by_id[r['id']] for r in balanced_pack(data['dev'])]
report=dict(checkpoint=str((run/'latest-training.pt').relative_to(W)),
            frozen_schema_weights_unchanged=model.verify_logic(),
            actual_forward_calls=dict(calls),
            truth_operator_modules_in_generator=[name for name,_ in model.named_modules() if 'logic_operator' in name],
            direct_buf_not_answers=outputs,
            last_saved_raw_generator_balanced_pack=pack_quality(pack),
            formal_operator_test=json.loads((W/'mandatory-logic-check-20261026.json').read_text(encoding='utf-8')),
            conclusion='Frozen lexical/role schemas are not a truth-table execution path. The raw generator must learn logical operations; the separate formal runtime already computes them correctly.')
(W/'AUDYT_PRZEPLYWU_LOGIKI_20261026.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='formal_operator_test'},ensure_ascii=False),flush=True)
