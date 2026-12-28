from pathlib import Path
import json,random,torch
from system import TSISystem
from language import LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;torch.set_num_threads(1);r=random.Random(38194725)
pool=torch.load(ROOT/'artifacts/word_language_stabilization/frozen_pool.pt',weights_only=True)['batches']
patterns={op:[] for op in range(7)};blocked=set()
for batch in pool:
 for row in batch:
  replacements={row['spans'][0]: (row['spans'][1]+1,'{a}')}
  if row['operator'] not in [0,6]:replacements[row['spans'][2]]=(row['spans'][3]+1,'{b}')
  text=row['text']
  for start,(end,value) in sorted(replacements.items(),reverse=True):text=text[:start]+value+text[end:]
  if text not in patterns[row['operator']]:patterns[row['operator']].append(text)
for path in ROOT.glob('artifacts/**/training_names_seen.json'):blocked.update(json.loads(path.read_text(encoding='utf-8')))
rows=[]
for op,templates in patterns.items():
 for template_id,template in enumerate(r.sample(templates,min(3,len(templates)))):
  for family in ['ASCII','numbered_near','Polish','different_length','single_letter']:
   for sample in range(10):
    for attempt in range(10000):
     if family=='single_letter':a,b=r.sample('ABCDEFGHIJKLMNOPQRSTUVWXYZ',2)
     elif family=='numbered_near':a='rek'+str(r.randrange(100000,999999));b=a+'8'
     elif family=='Polish':a='źródło'+str(r.randrange(100000,999999));b='pamięć'+str(r.randrange(100000,999999))
     else:
      a=''.join(r.choices('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789',k=4));b=''.join(r.choices('abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789',k=12 if family=='different_length' else 4))
     if family=='single_letter' or (a not in blocked and b not in blocked):break
    else:raise RuntimeError('Fresh generator exhausted')
    rows.append(dict(text=template.format(a=a,b=b),operator=LANGUAGE_OPERATORS[op],arguments=[a] if op in [0,6] else [a,b],family=family,template_id=str(op)+'_'+str(template_id)))
(ROOT/'artifacts/word_name_invariance_frozen.json').write_text(json.dumps(rows,ensure_ascii=False),encoding='utf-8')
report=dict(seed=38194725,scope='Read-only parse probe; same template with substituted names; single letters are known characters, not unseen tokens; multi-character names excluded tracked training',arms={})
for path in [ROOT/'artifacts/word_language/step_300.pt',ROOT/'artifacts/word_language_stabilization/step_500.pt',ROOT/'artifacts/word_language_operator_balance/step_700.pt']:
 system=TSISystem(path);groups={};errors=[];templates={}
 for row in rows:
  out=system.language.interpret(row['text']);o=out['operator']==row['operator'];a=out['arguments']==row['arguments'];g=groups.setdefault(row['family'],dict(n=0,operator=0,arguments=0,exact=0));g['n']+=1;g['operator']+=o;g['arguments']+=a;g['exact']+=o and a;templates.setdefault(row['template_id'],set()).add(out['operator'])
  if not(o and a) and len(errors)<20:errors.append(dict(row=row,result=out))
 report['arms'][str(path)]=dict(groups=groups,templates_with_name_dependent_operator=sum(len(v)>1 for v in templates.values()),total_templates=len(templates),error_examples=errors)
(ROOT.parents[1]/'outputs/TSI_JEZYK_WPLYW_SAMYCH_NAZW.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:dict(groups=v['groups'],varying=v['templates_with_name_dependent_operator']) for k,v in report['arms'].items()}),flush=True)
