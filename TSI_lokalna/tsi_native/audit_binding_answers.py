"""Audit saved answers for role errors hidden by the old value-only metric."""
from pathlib import Path
import json,re
W=Path(__file__).resolve().parent
folder=W/'relational-binding-20261023-v3'
report=json.loads((folder/'evaluation-235.json').read_text(encoding='utf-8'))
flagged=[]
for row in report['outputs']:
    if row['kind']=='time' and row['correct'] and 'poprzednia godzina' in row['generated'].lower() and not any(term in row['prompt'].lower() for term in ['wcześniej','poprzedni','stara godzina']):
        flagged.append({'prompt':row['prompt'],'generated':row['generated'],'reason':'Answer introduces a previous-time role absent from the question.'})
result={'original_value_only_correct':report['correct'],'total':report['total'],'additional_role_errors':flagged,'remaining_after_this_audit':report['correct']-len(flagged),'scope':'Targeted audit of saved development outputs, not a complete semantic evaluation or a blind test.','deployed':False}
(folder/'role-audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
