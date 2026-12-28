"""Complete Polish examples, provenance, tree-disjoint splits, no answer slicing."""
import hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).parent/'dialogue_data'
def key(text):return re.sub(r'\s+',' ',text.casefold()).strip()
def main():
 aya=json.loads((ROOT/'aya/polish-pairs.json').read_text(encoding='utf-8'))
 candidates=json.loads((ROOT/'oasst1/polish-candidates.json').read_text(encoding='utf-8'))
 # Human-reviewed OASST examples; rejected spam and incorrect/unstable claims.
 approved=[4,5,6,8,24,28,31,39,47,48,54,56,69,71]
 rows=[];seen=set();excluded=0
 for item in aya+[{**candidates[i],'dataset':'OpenAssistant/oasst1'} for i in approved]:
  if not item['source'] or not item['answer']:continue
  if len(item['source'].encode())+2>512 or len(item['answer'].encode())+1>384:
   excluded+=1;continue
  normalized=key(item['source'])
  if normalized in seen:continue
  seen.add(normalized)
  group=item.get('tree_id') or hashlib.sha256(normalized.encode()).hexdigest()
  bucket=int(hashlib.sha256(group.encode()).hexdigest()[:8],16)%10
  split='validation' if bucket==0 else 'test' if bucket==1 else 'train'
  rows.append({**item,'group':group,'split':split,'license':'Apache-2.0'})
 data={s:[r for r in rows if r['split']==s] for s in ('train','validation','test')}
 assert all(data.values())
 assert not set(r['group'] for r in data['train'])&set(r['group'] for r in data['test']+data['validation'])
 (ROOT/'polish-dialogue-curriculum.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
 manifest=dict(counts={k:len(v) for k,v in data.items()},excluded_complete_but_too_long=excluded,
  source_context=512,max_complete_answer=384,answers_truncated=False,
  datasets=['CohereLabs/aya_dataset','OpenAssistant/oasst1'],licenses=['Apache-2.0'])
 (ROOT/'curriculum-manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
 print(json.dumps(manifest),flush=True)
if __name__=='__main__':main()
