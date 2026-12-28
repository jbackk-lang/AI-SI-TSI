import json
from pathlib import Path
from .runtime import load_runtime
from .test_discourse import ENTITIES,mention,reference

def main():
 runtime=load_runtime();cases=[]
 for name,pronoun,expected in [('ola','ona','Ola śpi. Ona czyta.'),('ewa','ona','Ewa śpi. Ona czyta.'),('kot','on','Kot śpi. On śpi.')]:
  ref=reference(pronoun)
  if name=='kot':ref['data']['predicate']='spać'
  cases.append(([mention(name),ref],expected))
 ref=reference();ref.update(connector=', ponieważ ',options={'tense':'past'})
 cases.append(([mention('ola'),ref],'Ola śpi, ponieważ ona czytała.'))
 for chosen in ('ola','ewa'):
  cases.append(([mention('ola','widzieć',object={'entity':'ewa'}),reference(referent=chosen)],'Ola widzi Ewę. Ona czyta.'))
 ref=reference('on');ref['data']['predicate']='spać'
 cases.append(([mention('ola','widzieć',object={'entity':'kot'}),ref],'Ola widzi kota. On śpi.'))
 outputs=[]
 for clauses,expected in cases:
  result=runtime.respond_clauses(clauses,ENTITIES)
  outputs.append(dict(clauses=clauses,expected=expected,response=result,exact=bool(result.get('text')==expected and result.get('plan_match'))))
 controls=[]
 for clauses,reason in [([reference()],'reference_missing'),([mention('ola','widzieć',object={'entity':'ewa'}),reference()],'reference_ambiguous'),([mention('ola'),reference('on',referent='ola')],'reference_not_active_or_incompatible'),([reference(),mention('ola')],'reference_missing')]:
  result=runtime.respond_clauses(clauses,ENTITIES)
  controls.append(dict(response=result,exact=result.get('reason')==reason and not result.get('text')))
 report=dict(exact=sum(x['exact'] for x in outputs),total=len(outputs),controls_exact=sum(x['exact'] for x in controls),controls_total=len(controls),logic_verified=runtime.logic.verify(),reference_rules_verified=runtime.discourse.verify(),outputs=outputs,controls=controls,scope='explicit clause roles and entity registry')
 (Path(__file__).parent/'data/grammar/discourse-runtime-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 print(json.dumps({k:v for k,v in report.items() if k not in ('outputs','controls')}))
 for row in outputs:print(row['response'].get('text'),row['exact'])
if __name__=='__main__':main()
