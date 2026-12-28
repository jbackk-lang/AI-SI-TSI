from pathlib import Path
import json
def assess_report(report_path,fixture_path,policy_path):
 report=json.loads(Path(report_path).read_text(encoding='utf-8'));rows=json.loads(Path(fixture_path).read_text(encoding='utf-8'));policy=json.loads(Path(policy_path).read_text(encoding='utf-8'));arms=list(report['arms'].items());baseline=arms[0][1];result=[]
 for path,arm in arms[1:]:
  metrics=dict(semantic_lost=0,semantic_gained=0,answer_lost=0,answer_gained=0,protected_semantic_lost=0)
  for i,row in enumerate(rows):
   old=baseline['answers'][i]==row['gold'];new=arm['answers'][i]==row['gold'];os=baseline['semantic_correct'][i];ns=arm['semantic_correct'][i];metrics['answer_lost']+=int(old and not new);metrics['answer_gained']+=int(not old and new);metrics['semantic_lost']+=int(os and not ns);metrics['semantic_gained']+=int(not os and ns)
   protected=any(row['group'].startswith(g) for g in policy['protected_groups']);metrics['protected_semantic_lost']+=int(protected and os and not ns)
  cost=policy['harm_weights']['semantic_regression']*metrics['semantic_lost']+policy['harm_weights']['answer_regression']*metrics['answer_lost'];feasible=cost<=policy['epsilon'] and metrics['protected_semantic_lost']<=policy['protected_semantic_budget'];result.append(dict(path=path,metrics=metrics,weighted_harm=cost,feasible=feasible))
 feasible=[x for x in result if x['feasible']];selected=max(feasible,key=lambda x:(x['metrics']['semantic_gained'],x['metrics']['answer_gained']))['path'] if feasible else None
 for x in result:
  x['pareto_dominated']=any(y is not x and y['weighted_harm']<=x['weighted_harm'] and y['metrics']['semantic_gained']>=x['metrics']['semantic_gained'] and y['metrics']['answer_gained']>=x['metrics']['answer_gained'] and (y['weighted_harm']<x['weighted_harm'] or y['metrics']['semantic_gained']>x['metrics']['semantic_gained'] or y['metrics']['answer_gained']>x['metrics']['answer_gained']) for y in result)
 return {'scope':'Diagnostic checkpoint selection ONLY, no deployment or changes to model outputs','policy':policy,'source':arms[0][0],'candidates':result,'selected_for_next_validation':selected,'activation':False}
if __name__=='__main__':
 import sys
 result=assess_report(*sys.argv[1:4]);Path(sys.argv[4]).write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8');print(json.dumps(result,ensure_ascii=False))
