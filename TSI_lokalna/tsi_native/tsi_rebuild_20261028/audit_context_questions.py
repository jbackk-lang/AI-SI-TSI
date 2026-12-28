import json
import sys
from pathlib import Path
from .runtime import load_runtime
from .test_context_questions import CASES,CONTROLS

def main():
 runtime=load_runtime();outputs=[];controls=[]
 for context,question,answers in CASES:
  expected=', '.join(answers)+'.'
  out=runtime.answer(json.dumps(dict(context=context,question=question),ensure_ascii=False),task='ask_context')
  outputs.append(dict(context=context,question=question,expected=expected,response=out,exact=bool(out.get('text')==expected and out.get('plan_match') and out.get('context_answers')==answers and out.get('context_evidence'))))
 for context,question,status,reason in CONTROLS:
  out=runtime.answer_from_context(context,question)
  controls.append(dict(context=context,question=question,response=out,exact=out.get('status')==status and out.get('reason')==reason and not out.get('text')))
 report=dict(exact=sum(x['exact'] for x in outputs),total=len(outputs),controls_exact=sum(x['exact'] for x in controls),controls_total=len(controls),logic_verified=runtime.logic.verify(),question_rules_verified=runtime.context_questions.verify(),native_morphology_imported=any(n in sys.modules for n in ('morfeusz2','_morfeusz2')),scope='case questions over the current parsed context; dictionary constraints and neural answer emission',outputs=outputs,controls=controls)
 (Path(__file__).parent/'data/grammar/questions-runtime-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in report.items() if k not in ('outputs','controls')}))
 for row in outputs:
  if not row['exact']:print(row['question'],row['response'].get('text'),row['response'].get('reason'))
if __name__=='__main__':main()
