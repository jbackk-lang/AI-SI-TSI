"""Prepare licensed real dialogues; keep conversation trees in separate splits."""
from pathlib import Path
import urllib.request, gzip, json, hashlib, collections
from tokenizers import Tokenizer
W=Path(__file__).resolve().parent
O=W/'open-dialogue-2026-10-21';O.mkdir(exist_ok=True)
url='https://huggingface.co/datasets/OpenAssistant/oasst1/resolve/main/2023-04-12_oasst_ready.messages.jsonl.gz'
raw=O/'messages.jsonl.gz'
if not raw.exists():
    with urllib.request.urlopen(url,timeout=90) as r, raw.with_suffix('.part').open('wb') as f:
        total=0
        while chunk:=r.read(1024*1024):
            total+=len(chunk)
            if total>80_000_000:raise ValueError('Download size limit')
            f.write(chunk)
    raw.with_suffix('.part').replace(raw)
for name in ('LICENSE','README.md'):
    with urllib.request.urlopen('https://huggingface.co/datasets/OpenAssistant/oasst1/resolve/main/'+name,timeout=60) as r:
        (O/('SOURCE_'+name)).write_bytes(r.read(100000))
rows=[json.loads(s) for s in gzip.open(raw,'rt',encoding='utf-8')]
byid={r['message_id']:r for r in rows}
tok=Tokenizer.from_file(str(W/'tokenizer.json'))
out={k:[] for k in ('train','dev','test')};counts=collections.Counter();seen={}
for r in rows:
    if r.get('lang')!='pl' or r.get('role')!='assistant':continue
    if r.get('deleted') or r.get('review_result') is False or r.get('rank') not in (0,None):counts['quality_rejected']+=1;continue
    chain=[];p=r;visited=set()
    while p and p['message_id'] not in visited:
        visited.add(p['message_id']);chain.append(p);p=byid.get(p.get('parent_id'))
    chain.reverse()
    if len(chain)<2 or chain[-2]['role']!='prompter' or any(x.get('deleted') for x in chain):continue
    answer=r['text'].strip()
    if len(answer)<15:continue
    # Preserve whole dialogue. Never silently truncate long examples.
    prompt='\n'.join(('Użytkownik: ' if x['role']=='prompter' else 'TSI: ')+x['text'].strip() for x in chain[:-1]) if len(chain)>2 else chain[0]['text'].strip()
    if len(tok.encode(prompt).ids)+len(tok.encode(answer).ids)+4>512:counts['context_rejected']+=1;continue
    fingerprint=hashlib.sha256(' '.join(prompt.casefold().split()).encode()).hexdigest()
    if fingerprint in seen:counts['duplicate']+=1;continue
    tree=r['message_tree_id'];bucket=int(hashlib.sha256(tree.encode()).hexdigest()[:8],16)%10
    split='test' if bucket==0 else 'dev' if bucket==1 else 'train'
    seen[fingerprint]=split
    out[split].append({'prompt':prompt,'answer':answer,'kind':'real_polish_dialogue','tree_id':tree,'message_id':r['message_id'],'source':url})
for a in out:
    for b in out:
        if a!=b:assert not {r['tree_id'] for r in out[a]}&{r['tree_id'] for r in out[b]}
(O/'dataset.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
manifest={'source':url,'license':'Apache-2.0; see SOURCE_LICENSE','raw_sha256':hashlib.sha256(raw.read_bytes()).hexdigest(),'counts':{k:len(v) for k,v in out.items()},'filters':dict(counts),'split':'sha256 of complete conversation tree; no tree crosses splits','context':512,'selection':'Polish, reviewed-not-rejected, best-ranked replies, complete context, exact normalized prompt deduplication','limitations':'Quality metadata is not factual verification. Small Polish subset; no claim of broad language mastery.'}
(O/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(manifest,ensure_ascii=False),flush=True)
