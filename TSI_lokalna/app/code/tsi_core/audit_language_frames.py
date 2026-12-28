from pathlib import Path
import json,torch,collections,re
ROOT=Path(__file__).parent;torch.set_num_threads(1)
def frame(row):
 text=row['text'];spans=row['spans'];subs={}
 for h in [0,2]:subs[(spans[h],spans[h+1]+1)]='{A}' if h==0 else '{B}'
 # Unary duplicate spans need one shared placeholder.
 if spans[:2]==spans[2:]:subs={(spans[0],spans[1]+1):'{A}'}
 for (a,b),value in sorted(subs.items(),reverse=True):text=text[:a]+value+text[b:]
 return text
pool=torch.load(ROOT/'artifacts/word_language_stabilization/frozen_pool.pt',weights_only=True)['batches']
recent=[]
for step in range(1701,1801):recent.extend(torch.load(ROOT/f'artifacts/word_body_attention/control/step_{step}.pt',weights_only=True,map_location='cpu')['last_batch'])
report={'scope':'Saved training batches; no training or changes to weights','training':{}}
vocab=set();allframes=set()
for name,rows in [('historical_pool',[r for b in pool for r in b]),('last_100_updates',recent)]:
 counts=collections.Counter();labels=collections.defaultdict(set);groups=collections.Counter();words=collections.Counter()
 for row in rows:
  f=frame(row);counts[f]+=1;labels[f].add(row['operator']);groups[row.get('group','unspecified')]+=1
  words.update(re.findall(r'\w+',f.lower()));allframes.add(f)
 vocab.update(words)
 report['training'][name]={'rows':len(rows),'unique_frames':len(counts),'groups':dict(groups),'top_frames':counts.most_common(20),'singleton_frames':sum(n==1 for n in counts.values()),'conflicting_exact_frame_labels':{k:list(v) for k,v in labels.items() if len(v)>1},'word_counts':dict(words)}
fixture=json.loads((ROOT/'artifacts/body_attention_validation_frozen.json').read_text(encoding='utf-8'))
testframes={}
for row in fixture:
 f=row['instruction'];args=row['arguments']
 for value,key in sorted([(args[0],'{A}'),(args[-1],'{B}')],key=lambda x:len(x[0]),reverse=True):
  if args[0]==args[-1]:key='{A}'
  f=f.replace(value,key)
 g=row['group'].rsplit('_family',1)[0];testframes.setdefault(g,set()).add(f)
report['validation_frame_coverage']={g:{'unique_frames':len(fs),'exact_seen_training':sum(f in allframes for f in fs),'unseen_words':sorted(set(w for f in fs for w in re.findall(r'\w+',f.lower()))-vocab),'frames':sorted(fs)} for g,fs in testframes.items()}
d=json.loads((ROOT.parents[1]/'outputs/TSI_UWAGA_TRESC_SWIEZY_TEST.json').read_text(encoding='utf-8'))
report['latest_validation']={}
for path,arm in d['arms'].items():
 groups={}
 for name,x in arm['groups'].items():
  g=groups.setdefault(name.rsplit('_family',1)[0],{'n':0,'answer':0,'exact_parse':0})
  for k in g:g[k]+=x[k]
 report['latest_validation'][path]={'groups':groups,'lost':arm['lost'],'gained':arm['gained'],'lost_semantic_correct':arm['lost_semantic_correct']}
(ROOT.parents[1]/'outputs/TSI_AUDYT_RAM_TRENINGU.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'training':{k:{z:v[z] for z in ['rows','unique_frames','singleton_frames','conflicting_exact_frame_labels']} for k,v in report['training'].items()},'coverage':report['validation_frame_coverage'],'validation':report['latest_validation']},ensure_ascii=False),flush=True)
