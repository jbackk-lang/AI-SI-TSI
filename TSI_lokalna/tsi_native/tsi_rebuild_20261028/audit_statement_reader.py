import json
import sys
from pathlib import Path
from .runtime import load_runtime
from .test_statement_reader import CASES,CONTROLS

def main():
 runtime=load_runtime();outputs=[];controls=[]
 for text,expected in CASES:
  result=runtime.answer(text,task='compose_text')
  outputs.append(dict(input=text,expected=expected,response=result,exact=bool(result.get('text')==expected and result.get('plan_match') and result.get('statement_reading',{}).get('all_tokens_assigned') and result.get('roles_supplied_by_user') is False)))
 for text,status,reason in CONTROLS:
  result=runtime.answer(text,task='compose_text')
  controls.append(dict(input=text,response=result,expected_status=status,expected_reason=reason,exact=result.get('status')==status and result.get('reason')==reason and not result.get('text')))
 report=dict(exact=sum(x['exact'] for x in outputs),total=len(outputs),controls_exact=sum(x['exact'] for x in controls),controls_total=len(controls),logic_verified=runtime.logic.verify(),grammar_verified=runtime.agreement.verify(),reader_rules_verified=runtime.statement_reader.verify(),native_morphology_imported=any(n in sys.modules for n in ('morfeusz2','_morfeusz2')),scope='complete simple statements; dictionary-based role constraints; neural plan emission',outputs=outputs,controls=controls)
 (Path(__file__).parent/'data/grammar/statement-runtime-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in report.items() if k not in ('outputs','controls')}))
 for row in outputs:
  if not row['exact']:print(row['input'],row['response'].get('text'),row['response'].get('reason'))
if __name__=='__main__':main()
