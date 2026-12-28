"""Source-disjoint learning/control sets; known sources remain training-only."""
import hashlib,urllib.parse

def key(row):
 return urllib.parse.unquote(row.get('source_url','') or row.get('source_page','') or row['source_title']).rstrip('/').casefold()
def variant(row,number):
 text=row['answer'];title=row.get('source_page',row['source_title'])
 patterns=[f'Przeczytaj fragment: {text}\nCo oznacza tutaj pojęcie „{title}”?',f'Na podstawie tekstu wyjaśnij pojęcie „{title}”.\nTekst: {text}',f'Tekst: {text}\nPytanie: Jak autor wyjaśnia pojęcie „{title}”?']
 return {**row,'prompt':patterns[number],'kind':'web_source_reading'}
def curriculum(rows,memory,seen_sources=()):
 known={key(r) for r in rows if r['prompt'] in memory} | set(seen_sources)
 groups={'train':[],'dev':[],'test':[]};membership={}
 for row in rows:
  k=key(row);bucket=int(hashlib.sha256(k.encode()).hexdigest()[:8],16)%5
  split='train' if k in known or bucket<3 else 'dev' if bucket==3 else 'test'
  membership[k]=split
  groups[split].extend([row,variant(row,0),variant(row,1)] if split=='train' else [variant(row,2)])
 return groups,{'policy':'canonical source split, known sources never counted as unseen','sources':membership,'train_sources':sum(s=='train' for s in membership.values()),'dev_sources':sum(s=='dev' for s in membership.values()),'test_sources':sum(s=='test' for s in membership.values())}
