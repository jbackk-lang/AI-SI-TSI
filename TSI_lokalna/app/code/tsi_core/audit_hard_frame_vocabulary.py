from pathlib import Path
import json,torch,re,collections,hashlib
ROOT=Path(__file__).parent;torch.set_num_threads(1);out=ROOT.parents[1]/'outputs/TSI_JEZYK_POKRYCIE_SLOW_TRUDNE_RAMY.json'
if out.exists():raise RuntimeError('Audit exists')
rows={};sources=[];hashes=set()
def collect(x):
 if isinstance(x,dict):
  if isinstance(x.get('text'),str) and isinstance(x.get('spans'),(list,tuple)):rows[(x['text'],tuple(x['spans']))]=x
  else:
   for v in x.values():collect(v)
 elif isinstance(x,(list,tuple)):
  for v in x:collect(v)
for path in ROOT.glob('artifacts/**/frozen_pool.pt'):
 digest=hashlib.sha256(path.read_bytes()).hexdigest()
 if digest in hashes:continue
 hashes.add(digest);data=torch.load(path,weights_only=True);collect(data);sources.append(str(path))
# Actual updated batches of the two latest source stages, not merely generated pools.
for folder in ['word_frame_curriculum/balanced_frames','word_lexical_comparison/lexical']:
 for path in sorted((ROOT/'artifacts'/folder).glob('step_*.pt')):
  cp=torch.load(path,weights_only=True);collect(cp.get('last_batch',[]))
 sources.append(folder+'/step_* actual last_batch')
def normalized(row):
 text=row['text'];spans=row['spans'];subs={}
 for h in [0,2]:subs[(spans[h],spans[h+1]+1)]='ARG'
 for (a,b),v in sorted(subs.items(),reverse=True):text=text[:a]+v+text[b:]
 return text.lower()
words=collections.Counter();pairs=collections.Counter();frames=set()
for row in rows.values():
 f=normalized(row);frames.add(f);tokens=re.findall(r'[^\W\d_]+',f,flags=re.UNICODE);words.update(tokens);pairs.update(zip(tokens,tokens[1:]))
fixture=json.loads((ROOT/'artifacts/lexical_broad_validation_frozen.json').read_text(encoding='utf-8'));testframes={}
for row in fixture:
 text=row['instruction']
 for a in sorted(set(row['arguments']),key=len,reverse=True):text=text.replace(a,'ARG')
 testframes.setdefault(row['group'].rsplit('_family',1)[0],set()).add(text.lower())
coverage={}
for group,fs in testframes.items():
 coverage[group]=[]
 for f in sorted(fs):
  ts=re.findall(r'[^\W\d_]+',f,flags=re.UNICODE);coverage[group].append({'frame':f,'exact_seen_in_saved_training':f in frames,'word_training_counts':{w:words[w] for w in sorted(set(ts))},'unseen_words':[w for w in sorted(set(ts)) if not words[w]],'unseen_adjacent_pairs':[' '.join(p) for p in zip(ts,ts[1:]) if not pairs[p]]})
report={'scope':'All distinct saved frozen language pools + actual batches balanced1900/lexical1950; NOT exhaustive historical checkpoint lineage; quality-only mined rows excluded; TEST read-only no training','unique_rows':len(rows),'unique_frames':len(frames),'sources':sources,'coverage':coverage}
out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'unique_rows':len(rows),'coverage':coverage},ensure_ascii=False),flush=True)
