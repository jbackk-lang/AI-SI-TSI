"""Category retrieval and raw generation measured separately; no training."""
import hashlib
import io
import json
import re
import sqlite3
import time
from pathlib import Path
import torch
from tsi_clean_core import CleanTSI

W=Path(__file__).resolve().parent
torch.set_num_threads(1)
sources=json.loads((W/'data/native_lexical_sources.json').read_text(encoding='utf-8'))
head=json.loads((W/'TSI_LEARNING_HEAD.json').read_text(encoding='utf-8'))
blob=(W/head['checkpoint']).read_bytes()
assert hashlib.sha256(blob).hexdigest()==head['sha256']
ck=torch.load(io.BytesIO(blob),map_location='cpu',weights_only=True)
m=CleanTSI(**ck['config']);m.load_state_dict(ck['weights']);m.eval()
del ck,blob

def connect(key):
    return sqlite3.connect(Path(sources[key]).as_uri()+'?mode=ro',uri=True)

catalog=[]
with connect('dictionary') as db:
    for label,pos,preferred in [
        ('rzeczowniki','noun',('kot','dom','pies')),
        ('czasowniki','verb',('iść','mieć','robić')),
        ('przymiotniki','adj',('dobry','mały','duży')),
    ]:
        members={r[0] for r in db.execute('SELECT DISTINCT normal FROM entries WHERE pos=?',(pos,))}
        examples=[r[0] for r in db.execute('SELECT DISTINCT word FROM entries WHERE pos=? AND normal IN (?,?,?) ORDER BY normal',(pos,*preferred))]
        catalog.append(dict(group=label,members=members,examples=examples,source='entries.pos='+pos))
with connect('network') as db:
    for label,query,provenance in [
        ('imiona',"SELECT DISTINCT l.word,l.normal FROM lexemes l JOIN names n ON n.lexeme=l.id WHERE n.category='given_name'",'names.category=given_name'),
        ('zwierzęta',"SELECT DISTINCT l.word,l.normal FROM lexemes l JOIN edges e ON e.lexeme=l.id WHERE e.kind='hypernyms' AND e.target='zwierzę'",'direct hypernym: zwierzę (not all animal senses)'),
        ('chemia',"SELECT DISTINCT l.word,l.normal FROM lexemes l JOIN senses s ON s.lexeme=l.id JOIN topics t ON t.sense=s.id WHERE t.topic='chemistry'",'topics.topic=chemistry'),
    ]:
        rows=db.execute(query).fetchall()
        examples=[word for word,normal in sorted(rows,key=lambda r:r[1]) if 2<=len(word)<=12 and word.isalpha()][:3]
        catalog.append(dict(group=label,members={r[1] for r in rows},examples=examples,source=provenance))

results=[]
for group in catalog:
    assert len(group['examples'])==3 and all(w.casefold() in group['members'] for w in group['examples'])
    for mode in ('unassisted','given_dictionary_evidence'):
        prompt=f"Wypisz trzy słowa z grupy: {group['group']}."
        if mode=='given_dictionary_evidence':
            prompt=f"Słownik: {', '.join(group['examples'])}. Grupa: {group['group']}. Wypisz te trzy słowa."
        started=time.perf_counter()
        answer=m.generate_raw(prompt,max_tokens=64)
        evidence=m.last_lexical_evidence
        candidates=[re.sub(r'^\s*[\d.()•*\-]+\s*','',v).strip().strip('.') for v in re.split(r'[,;\n]+',answer['text']) if v.strip()]
        valid=list(dict.fromkeys(w.casefold() for w in candidates if w.casefold() in group['members']))
        results.append(dict(group=group['group'],mode=mode,input=prompt,**answer,
            distinct_valid_group_words=valid,passed=len(valid)>=3 and answer['termination']=='model_eos',
            seconds=round(time.perf_counter()-started,3),lexical_evidence_records=len(evidence['evidence']),
            automatic_category_retrieval_used=False))

report=dict(checkpoint=head['checkpoint'],step=head['step'],training_performed=False,
    weights_changed=False,production_changed=False,
    dictionary_groups=[dict(group=g['group'],member_count=len(g['members']),examples=g['examples'],source=g['source']) for g in catalog],
    category_retrieval_is_a_separate_database_diagnostic=True,
    input_path_limitation='NativeLexicon.prepare looks up words occurring in the request; it does not retrieve group members from POS, topics, names or hypernym tables.',
    outputs=results)
assert hashlib.sha256((W/head['checkpoint']).read_bytes()).hexdigest()==head['sha256']
(W/'SPRAWDZIAN_GRUP_SLOWNIKA_TSI_20261027.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(dictionary_groups=report['dictionary_groups'],outputs=[dict(group=r['group'],mode=r['mode'],answer=r['text'],passed=r['passed']) for r in results]),ensure_ascii=False),flush=True)
