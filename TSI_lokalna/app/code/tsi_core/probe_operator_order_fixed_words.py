from pathlib import Path
from collections import Counter
import torch,json
from system import TSISystem
from word_language import tokenize
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_OPERATOR_KOLEJNOSC_STALE_SLOWA.json'
if OUT.exists():raise RuntimeError('Completed diagnostic exists')
cache=torch.load(ROOT/'artifacts/body_linear_probe/training_cache.pt',weights_only=True);train=[r for r,rg in zip(cache['rows'],cache['row_ranges']) if rg[2]=='train'];model=TSISystem(ROOT/'artifacts/best/word_operator_control_50.pt').language;model.eval();before={k:v.clone() for k,v in model.state_dict().items()}
phrases=['podaj negację','oblicz koniunkcję','oblicz alternatywę','oblicz alternatywę rozłączną','oblicz implikację','oblicz równoważność','podaj wartość'];rows=[]
for op,phrase in enumerate(phrases):
 donors={}
 for r in train:
  if r['operator']==op:donors.setdefault(r.get('pair_id',r['text']),r)
 for donor in list(donors.values())[:6]:
  names=[donor['text'][a:b+1] for a,b in [donor['spans'][:2],donor['spans'][2:]]][:1 if op in [0,6] else 2];arguments=names[0] if len(names)==1 else names[0]+' i '+names[1]
  bodies=[phrase+': '+arguments+'.',arguments+': '+phrase+'.'];assert Counter(t[0] for t in tokenize(bodies[0]))==Counter(t[0] for t in tokenize(bodies[1]))
  for group,prefix,footer in [('plain','',''),('prefix','Dla aktualnego zapisu: ',''),('both','Dla aktualnego zapisu: ','; zapisz wynik bez dodatkowego komentarza.')]:
   for order,body in zip(['operator_first','operator_last'],bodies):rows.append(dict(text=prefix+body+footer,operator=op,arguments=names,group=group,order=order,pair_id=donor.get('pair_id')))
records=[]
with torch.no_grad():
 for start in range(0,len(rows),64):
  batch=rows[start:start+64];o,p,t=model([r['text'] for r in batch])
  for j,r in enumerate(batch):
   arity=len(r['arguments']);actual=[t[j][int(i)][0] for i in p[j].argmax(-1)[:arity]];op=int(o[j].argmax())==r['operator'];arg=actual==r['arguments'];ranks=[]
   for slot,name in enumerate(r['arguments']):
    positions=[k for k,word in enumerate(t[j]) if word[0]==name];score=p[j,slot,positions].max();ranks.append(int((p[j,slot]>score).sum())+1)
   records.append(dict(r,operator_correct=op,arguments_correct=arg,exact=op and arg,argument_ranks=ranks,predicted_operator=int(o[j].argmax()),predicted_arguments=actual))
summary={}
for group in ['plain','prefix','both','all']:
 for order in ['operator_first','operator_last']:
  rr=[r for r in records if (group=='all' or r['group']==group) and r['order']==order];summary[group+'_'+order]=dict(n=len(rr),exact=sum(r['exact'] for r in rr),operator=sum(r['operator_correct'] for r in rr),arguments=sum(r['arguments_correct'] for r in rr))
paired=[]
for j in range(0,len(records),2):
 a,b=records[j:j+2];assert a['pair_id']==b['pair_id'] and a['group']==b['group'];paired.append(dict(operator=a['operator'],group=a['group'],first_exact=a['exact'],last_exact=b['exact']))
assert all(torch.equal(v,before[k]) for k,v in model.state_dict().items())
OUT.write_text(json.dumps(dict(scope='READONLY diagnostic TRAIN-name examples. EXACT same lexical tokens including punctuation before/after operator phrase; grammar rendered instructions, no wordrules at inference. Phrases include wording possibly novel historically: paired comparison isolates order within these phrases but low scores do not prove lexical novelty alone. Names from TRAIN, not final independent test. No model updates.',summary=summary,paired_lost_when_moved_last=sum(r['first_exact'] and not r['last_exact'] for r in paired),paired_gained_when_moved_last=sum(not r['first_exact'] and r['last_exact'] for r in paired),records=records,weights_bitwise_unchanged=True),ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(summary),flush=True)
