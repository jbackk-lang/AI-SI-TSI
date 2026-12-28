from pathlib import Path
import json,torch
from torch import nn
from word_language import tokenize
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_KORPUS_GRANICE_TRYBY.json'
if OUT.exists():raise RuntimeError('Completed diagnosis exists')
store=ROOT/'artifacts/body_linear_probe'
cache=torch.load(store/'training_cache.pt',weights_only=True);cp=torch.load(store/'step_30.pt',weights_only=True)
probe=nn.Linear(128,1);probe.load_state_dict(cp['weights']);probe.eval()
with torch.no_grad():logits=probe(cache['features']).squeeze(-1)
labels=cache['labels'].bool();counts={};examples=[]
for row,(begin,end,split) in zip(cache['rows'],cache['row_ranges']):
 tokens=tokenize(row['text']);assert len(tokens)==end-begin
 l=logits[begin:end];gold=labels[begin:end];pred=l>=0
 # Structured diagnostic decoder uses neural logits only: maximum-score nonempty contiguous span.
 best=None
 for a in range(len(tokens)):
  score=0.
  for b in range(a,len(tokens)):
   score+=float(l[b])
   if best is None or score>best[0]:best=(score,a,b)
 span=torch.zeros_like(pred);span[best[1]:best[2]+1]=True
 g=counts.setdefault(split,dict(rows=0,independent_exact=0,contiguous_exact=0,span_repaired=0,span_regressed=0,name_tokens=0,names_missed=0,other_body_tokens=0,other_body_missed=0,context_tokens=0,context_accepted=0,rows_all_required_names_retained=0))
 g['rows']+=1;ie=bool((pred==gold).all());se=bool((span==gold).all());g['independent_exact']+=ie;g['contiguous_exact']+=se;g['span_repaired']+=not ie and se;g['span_regressed']+=ie and not se
 allnames=True
 for i,(word,a,b) in enumerate(tokens):
  name=any(a==s and b==e+1 for s,e in [row['spans'][:2],row['spans'][2:]])
  if name:g['name_tokens']+=1;g['names_missed']+=not bool(pred[i]);allnames=allnames and bool(pred[i])
  elif gold[i]:g['other_body_tokens']+=1;g['other_body_missed']+=not bool(pred[i])
  else:g['context_tokens']+=1;g['context_accepted']+=bool(pred[i])
 g['rows_all_required_names_retained']+=allnames
 if not ie and len(examples)<12:examples.append(dict(split=split,group=row['group'],missed_body=[tokens[i][0] for i in range(len(tokens)) if gold[i] and not pred[i]],accepted_context=[tokens[i][0] for i in range(len(tokens)) if not gold[i] and pred[i]]))
report=dict(scope='Readonly TRAIN diagnostic. Span decoder based solely on frozen learned logits, no gold at decoding; gold for metrics only. Not activated, no parser/answer improvement claim. Contiguous-body assumption limited to this generator.',source_sha=cp['source_sha'],counts=counts,examples=examples)
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(counts),flush=True)
