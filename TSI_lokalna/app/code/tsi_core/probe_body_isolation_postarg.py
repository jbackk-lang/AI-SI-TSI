from pathlib import Path
import torch,json,hashlib
from system import TSISystem
from word_language import tokenize
ROOT=Path(__file__).parent;torch.set_num_threads(1);OUT=ROOT.parents[1]/'outputs/TSI_KORPUS_IZOLACJA_OPERATOR_PO_ARGUMENTACH.json'
if OUT.exists():raise RuntimeError('Existing completed diagnostic')
cache=torch.load(ROOT/'artifacts/body_linear_probe/training_cache.pt',weights_only=True);source=ROOT/'artifacts/best/word_operator_control_50.pt';sha=hashlib.sha256(source.read_bytes()).hexdigest();model=TSISystem(source).language;model.eval();before={k:v.clone() for k,v in model.state_dict().items()}
# New diagnostic TRAIN forms with operator wording AFTER names, names from existing TRAIN only.
templates=['{a}: podaj negację.','{a} i {b}: oblicz koniunkcję.','{a} i {b}: oblicz alternatywę.','{a} i {b}: oblicz alternatywę rozłączną.','{a} i {b}: oblicz implikację w podanej kolejności.','{a} i {b}: oblicz równoważność.','{a}: podaj wartość.']
trainrows=[r for r,rg in zip(cache['rows'],cache['row_ranges']) if rg[2]=='train'];newrows=[];ranges=[];labels=[]
for op,template in enumerate(templates):
 donors=[r for r in trainrows if r['operator']==op][:4]
 for donor in donors:
  names=[donor['text'][a:b+1] for a,b in [donor['spans'][:2],donor['spans'][2:]]];body=template.format(a=names[0],b=names[1])
  for group,prefix,footer in [('plain','',''),('prefix','Dla aktualnego zapisu: ',''),('both','Dla aktualnego zapisu: ','; zapisz wynik bez dodatkowego komentarza.')]:
   text=prefix+body+footer;tokens=tokenize(text);start=len(prefix);stop=start+len(body);mask=[int(t[1]>=start and t[2]<=stop) for t in tokens];a=text.index(names[0],start);b=text.index(names[1],start) if op not in [0,6] else a
   newrows.append(dict(text=text,operator=op,spans=[a,a+len(names[0])-1,b,b+len(names[1])-1],group=group,pair_id=donor.get('pair_id','TRAIN')));ranges.append((len(labels),len(labels)+len(mask),'train'));labels.extend(mask)
cache['rows']=newrows;cache['row_ranges']=ranges;cache['labels']=torch.tensor(labels)
# Stratified bounded TRAIN only; no former held_names/held_combos rows.
buckets={}
for index,(row,rg) in enumerate(zip(cache['rows'],cache['row_ranges'])):
 if rg[2]=='train':buckets.setdefault((row['group'],row['operator']),[]).append(index)
ids=[i for bucket in buckets.values() for i in bucket[:4]];records=[]
def decode(o,p,t,row):
 count=1 if row['operator'] in [0,6] else 2;expected=[row['text'][a:b+1] for a,b in [row['spans'][:2],row['spans'][2:]]][:count];actual=[t[int(k)][0] for k in p[0].argmax(-1)[:count]];op=int(o[0].argmax())==row['operator'];arg=actual==expected;return dict(operator=op,arguments=arg,exact=op and arg)
for index in ids:
 row=cache['rows'][index];begin,end,split=cache['row_ranges'][index];tokens=tokenize(row['text']);labels=cache['labels'][begin:end].bool();bodyids=labels.nonzero().flatten().tolist();assert bodyids and bodyids==list(range(bodyids[0],bodyids[-1]+1));a,b=bodyids[0],bodyids[-1];bodytext=row['text'][tokens[a][1]:tokens[b][2]]
 with torch.no_grad():
  o,p,t=model([row['text']]);full={k:v.clone() for k,v in model.context_states.items()};_,_,tb=model([bodytext]);isolated={k:v.clone() for k,v in model.context_states.items()};assert [v[0] for v in tb[0]]==[v[0] for v in t[0][a:b+1]]
  h=full['sequence'].clone();h[:,a:b+1,:]=isolated['sequence'];patched=model.arguments(h).transpose(1,2).masked_fill(p<=-1e3,-1e4)
  weights=model.attention_score(h).squeeze(-1).softmax(-1);delta=model.attention_delta((weights[:,:,None]*h).sum(1));native=isolated['native_operator'];oponly=native+full['delta'];joint=native+delta
 variants={'baseline':decode(o,p,t[0],row),'isolated_args_only':decode(o,patched,t[0],row),'isolated_native_op_only':decode(oponly,p,t[0],row),'isolated_both_full_attention':decode(joint,patched,t[0],row)}
 arity=1 if row['operator'] in [0,6] else 2;required=[row['text'][x:y+1] for x,y in [row['spans'][:2],row['spans'][2:]]][:arity];last=max(row['spans'][1],row['spans'][3] if arity==2 else row['spans'][1]);postarg=any(v[1]>last and any(ch.isalnum() for ch in v[0]) for v in t[0][a:b+1])
 records.append(dict(training_index=index,group=row['group'],operator=row['operator'],unary=arity==1,valid_same_argument=arity==2 and required[0]==required[1],body_words_after_arguments=postarg,body_tokens=len(bodyids),outside_tokens=len(tokens)-len(bodyids),variants=variants))
summary={}
for name,predicate in [('all',lambda r:True),('unary',lambda r:r['unary']),('distinct_binary',lambda r:not r['unary'] and not r['valid_same_argument']),('valid_same_binary',lambda r:r['valid_same_argument']),('post_argument_words',lambda r:r['body_words_after_arguments'])]+[(g,lambda r,g=g:r['group']==g) for g in sorted(set(r['group'] for r in records))]:
 rr=[r for r in records if predicate(r)];summary[name]={}
 for mode in ['baseline','isolated_args_only','isolated_native_op_only','isolated_both_full_attention']:
  summary[name][mode]=dict(n=len(rr),exact=sum(r['variants'][mode]['exact'] for r in rr),operator=sum(r['variants'][mode]['operator'] for r in rr),arguments=sum(r['variants'][mode]['arguments'] for r in rr),lost=sum(r['variants']['baseline']['exact'] and not r['variants'][mode]['exact'] for r in rr),gained=sum(not r['variants']['baseline']['exact'] and r['variants'][mode]['exact'] for r in rr))
assert all(torch.equal(v,before[k]) for k,v in model.state_dict().items());assert hashlib.sha256(source.read_bytes()).hexdigest()==sha
OUT.write_text(json.dumps(dict(scope='Consultant-requested NEW diagnostic TRAIN post-argument operator wording, all names from existing TRAIN. Bounded READONLY mechanistic TRAIN intervention. Generator cached body labels only diagnostic. Rerun frozen bidirectional GRU on semantic body, patch BOTH direction states at corresponding original tokens, retain every outside token as argument competitor and recompute attention over FULL sequence in joint arm. No crop/wordrules/gold boundary at inference or model deployment. Separate from prior original-utterance restoration. Sampling4 pergroup/op bucket TRAIN only; not final generalization.',source_sha=sha,n=len(records),weights_bitwise_unchanged=True,summary=summary,records=records),indent=2),encoding='utf-8');print(json.dumps(summary['all']),flush=True)
