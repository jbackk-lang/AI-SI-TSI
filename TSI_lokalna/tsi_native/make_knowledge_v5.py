from pathlib import Path
W=Path(__file__).parent
s=(W/'train_knowledge_intent_v4.py').read_text(encoding='utf-8').replace('knowledge-intent-v4','knowledge-intent-v5')
addition="""augmented=[]
for row in train:
 if row['label'] in ('knowledge','web_lookup'):
  for prefix in ('Cześć. ', 'Chciałbym się czegoś dowiedzieć. ', 'Mam pytanie. '):
   augmented.append(dict(text=prefix+row['text'],label=row['label']))
train+=augmented
"""
s=s.replace('def pack(rows):',addition+'def pack(rows):')
(W/'train_knowledge_intent_v5.py').write_text(s,encoding='utf-8')
