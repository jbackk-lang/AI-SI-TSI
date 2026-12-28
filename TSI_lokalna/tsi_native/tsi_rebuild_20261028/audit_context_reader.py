import json
from pathlib import Path
from .runtime import load_runtime
from .test_context_reader import CASES

def main():
 runtime=load_runtime();outputs=[];controls=[]
 for text,expected in CASES:
  result=runtime.answer(text,task='compose_context')
  outputs.append(dict(input=text,expected=expected,response=result,exact=bool(result.get('text')==expected and result.get('plan_match') and result.get('roles_supplied_by_user') is False)))
 for text,reason in [('Ewa widzi Olę. Ona czyta.','reference_ambiguous'),('Ona czyta.','reference_missing'),('Ola czyta książkę. Ona śpi.','reference_ambiguous'),('Ola śpi.. Ewa czyta.','context_separator_not_enabled')]:
  result=runtime.answer(text,task='compose_context');controls.append(dict(input=text,response=result,exact=result.get('reason')==reason and not result.get('text')))
 report=dict(exact=sum(x['exact'] for x in outputs),total=len(outputs),controls_exact=sum(x['exact'] for x in controls),controls_total=len(controls),logic_verified=runtime.logic.verify(),reference_rules_verified=runtime.discourse.verify(),scope='dictionary reading of simple statements and third-person subject references',outputs=outputs,controls=controls)
 (Path(__file__).parent/'data/grammar/context-runtime-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in report.items() if k not in ('outputs','controls')}))
 for row in outputs:print(row['response'].get('text'),row['exact'])
if __name__=='__main__':main()
