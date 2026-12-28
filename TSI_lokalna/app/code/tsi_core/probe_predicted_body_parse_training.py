from pathlib import Path
import json,torch
from torch import nn
from word_language import tokenize
from language import LANGUAGE_OPERATORS
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_KORPUS_FRAGMENT_INTERPRETACJA_TRENING.json'
if OUT.exists():raise RuntimeError('Completed report exists; do not duplicate')
store=ROOT/'artifacts/body_linear_probe';cache=torch.load(store/'training_cache.pt',weights_only=True);cp=torch.load(store/'step_30.pt',weights_only=True)
probe=nn.Linear(128,1);probe.load_state_dict(cp['weights'])
with torch.no_grad():logits=probe(cache['features']).squeeze(-1)
rows=cache['rows'];cropped=[]
for row,(begin,end,split) in zip(rows,cache['row_ranges']):
 tokens=tokenize(row['text']);l=logits[begin:end];best=None
 for a in range(len(tokens)):
  score=0.
  for b in range(a,len(tokens)):
   score+=float(l[b])
   if best is None or score>best[0]:best=(score,a,b)
 cropped.append(row['text'][tokens[best[1]][1]:tokens[best[2]][2]])
system=TSISystem(ROOT/'artifacts/best/word_operator_control_50.pt')
def parse(texts):
 out=[]
 for i in range(0,len(texts),64):out.extend(system.language.interpret_batch(texts[i:i+64]))
 return out
original=parse([r['text'] for r in rows]);altered=parse(cropped);counts={};cases=[]
for i,(r,p,q,(_,_,split)) in enumerate(zip(rows,original,altered,cache['row_ranges'])):
 goldop=LANGUAGE_OPERATORS[r['operator']];goldargs=[r['text'][a:b+1] for a,b in [r['spans'][:2],r['spans'][2:]]]
 if goldop in ['READ','NOT']:goldargs=goldargs[:1]
 def correct(v):return v['operator']==goldop and v['arguments']==goldargs
 sc=correct(p);cc=correct(q);g=counts.setdefault(split,dict(n=0,source_exact=0,fragment_exact=0,lost=0,gained=0))
 g['n']+=1;g['source_exact']+=sc;g['fragment_exact']+=cc;g['lost']+=sc and not cc;g['gained']+=not sc and cc
 if sc!=cc:cases.append(dict(index=i,split=split,group=r['group'],source_correct=sc,fragment_correct=cc,source_parse=p,fragment_parse=q))
report=dict(scope='Diagnostic TRAIN only. Fragment selected ONLY by learned frozen probe logits; labels used solely for scoring. Neither cropping nor probe deployed. No answers/fact-solver claims; held splits within TRAIN corpus, not final heldout.',counts=counts,changed_cases=cases)
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(counts),flush=True)
