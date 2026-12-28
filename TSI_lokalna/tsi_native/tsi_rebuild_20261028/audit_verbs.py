import json
from pathlib import Path
from .runtime import load_runtime
from .test_verb_forms import CASES,CONTROLS

def main():
 runtime=load_runtime();outputs=[];controls=[]
 for subject,predicate,options,expected in CASES:
  out=runtime.respond_lemmas(dict(subject=subject,predicate=predicate),**options)
  outputs.append(dict(subject=subject,predicate=predicate,options=options,expected=expected,response=out,exact=bool(out.get('text')==expected and out.get('plan_match'))))
 for subject,predicate,options,status in CONTROLS:
  out=runtime.respond_lemmas(dict(subject=subject,predicate=predicate),**options)
  controls.append(dict(response=out,exact=out.get('status')==status and not out.get('text')))
 report=dict(exact=sum(x['exact'] for x in outputs),total=len(outputs),controls_exact=sum(x['exact'] for x in controls),controls_total=len(controls),logic_verified=runtime.logic.verify(),grammar_verified=runtime.agreement.verify(),outputs=outputs,controls=controls)
 (Path(__file__).parent/'data/grammar/verb-runtime-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in report.items() if k not in ('outputs','controls')}))
 for row in outputs:
  if not row['exact']:print(row['expected'],row['response'].get('text'),row['response'].get('status'))
if __name__=='__main__':main()
