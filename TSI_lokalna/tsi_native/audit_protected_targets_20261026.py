"""Separate historical language retention from mathematical correctness."""
import json,re
from pathlib import Path
from flexible_logic_curriculum import build_logic
from logical_rehearsal_cases import oracle_checks
W=Path(__file__).resolve().parent
rows=json.loads((W/'direct-cross-decoder-20261023-v1/report.json').read_text(encoding='utf-8'))['outputs']['guard']
rows += [dict(prompt=r['prompt'],answer=r['target']) for r in json.loads((W/'language-value-focus-20261026-v1/teaching-after.json').read_text(encoding='utf-8'))]
rows=list({(r['prompt'],r['answer']):r for r in rows}.values())
formal=[r for r in rows if re.search(r'\b(?:AND|OR|NOT|NAND|NOR|XOR|XNOR|IMPLIES|EQUIV|BUF)\b|[∧∨¬→⇒↔]',r['prompt'])]
wording=[dict(prompt=r['prompt'],answer=r['answer'],finding='Meeting-time value is supported; wording could be mistaken for the current clock time.',suggested='Godzina spotkania to '+re.search(r'\d+',r['answer'])[0]+'.') for r in rows if r['answer'].startswith('Aktualna godzina to')]
logic=build_logic();checks=oracle_checks()
answer_value_alphabet={r['answer'] for r in logic['train'] if r['kind']=='gate'}
assert answer_value_alphabet==set('TFU') and len(formal)==0 and len(rows)==39
report=dict(native_auxiliary_language_guard_count=len(rows),formal_TFU_cases_in_that_guard=len(formal),
    native_guard_is_not_the_integrated_decoder_conversation_test=True,
    formal_targets_come_from_independent_truth_rules_not_previous_model_replies=True,
    truth_reference_self_checks=checks,formal_lesson_counts={k:len(v) for k,v in logic.items()},
    historical_wording_review=wording,training_targets_automatically_changed=False,
    no_bad_historical_TFU_answer_frozen_by_the_39_case_guard=True,
    required_reporting='Report native-language retention, integrated-decoder answers and formal logic accuracy separately.')
(W/'AUDYT_WZORCOW_TSI_20261026.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='historical_wording_review'},ensure_ascii=False))
