"""Dictionary reading curriculum, split by lemma rather than prompt wording.

These lessons teach source-field selection, not semantic understanding.
Definitions and provenance remain attached for the subsequent meaning stage.
"""
import hashlib,json,sqlite3
from pathlib import Path
from tsi_lexical_wire import prepare_lexical_input,PROTOCOL
W=Path(__file__).resolve().parent
config=json.loads((W/'data/native_lexical_sources.json').read_text(encoding='utf-8'))
priority=json.loads((W/'CODZIENNE_SLOWNICTWO_TSI_20261027.json').read_text(encoding='utf-8'))
preferred={r['word'].casefold() for group in priority['groups'].values() for r in group}
pos_names={'noun':'rzeczownik','verb':'czasownik','adj':'przymiotnik'}
with sqlite3.connect(Path(config['dictionary']).as_uri()+'?mode=ro',uri=True) as db:
    candidates=db.execute('SELECT id,word,pos,senses,source FROM entries WHERE pos IN (?,?,?) ORDER BY id',tuple(pos_names)).fetchall()
candidates.sort(key=lambda r:(r[1].casefold() not in preferred,r[0]))
chosen=[];seen=set();counts={p:0 for p in pos_names}
for identifier,word,pos,senses,source in candidates:
    normal=word.casefold()
    if normal in seen or not word.isalpha() or not word.islower() or not 2<=len(word)<=10 or counts[pos]>=40:continue
    parsed=json.loads(senses)
    glosses=[g for sense in parsed for g in sense.get('glosses',[]) if isinstance(g,str) and g.strip()]
    if not glosses:continue
    seen.add(normal);counts[pos]+=1
    chosen.append(dict(id=identifier,word=word,pos=pos_names[pos],gloss=glosses[0],source=source,
                       selected_entry_only=True,other_meanings_not_denied=True))
assert len(chosen)==120,counts
chosen.sort(key=lambda r:hashlib.sha256(('tsi-fields-20261028:'+r['word']).encode()).hexdigest())
dev_records=chosen[:24];train_records=chosen[24:]
def row(record,field,reverse):
    question='Podaj słowo z wpisu.' if field=='NAZWA' else 'Podaj część mowy z wpisu.'
    wire_record=dict(id=str(record['id']),word=record['word'],form=record['word'],
                     pos=record['pos'],source=record['source'],glosses=[record['gloss']])
    prepared=prepare_lexical_input(question,[wire_record],1022,include_meaning=False,
        field_order=('zrodlo','forma','czesc_mowy','slowo','id') if reverse else None)
    return dict(status='ready',task='lemma',field=field,lemma=record['word'],
                text=prepared['text'],protocol=PROTOCOL,record_spans=prepared['record_spans'],
                answer=record['word'] if field=='NAZWA' else record['pos'],
                source_entry=record['id'],source=record['source'],
                scope='reference_reading_not_meaning_inference')
train=[row(r,f,(i+j)%2==0) for i,r in enumerate(train_records) for j,f in enumerate(('NAZWA','GRUPA'))]
dev=[row(r,'NAZWA' if i%2==0 else 'GRUPA',i%3==0) for i,r in enumerate(dev_records)]
assert not {r['lemma'].casefold() for r in train}&{r['lemma'].casefold() for r in dev}
assert not {r['text'] for r in train}&{r['text'] for r in dev}
legacy=json.loads((W/'data/two_teachers_20261028.json').read_text(encoding='utf-8'))
train += [r for r in legacy['train'] if r['task']=='operator']
result=dict(schema='tsi.general-reference-lessons/1',train=train,dev=dev,
            lexical_protocol=PROTOCOL,
            records=chosen,teacher_sources=['existing local dictionary; entry IDs preserved','ExactArithmetic/Fraction'],
            train_lemmas=len(train_records),heldout_lemmas=len(dev_records),
            lemma_overlap=0,semantic_understanding_claimed=False,weights_trained=False,
            plan='source selection, then independent meaning-use tasks; never equate the two')
path=W/'data/general_reference_lessons_20261028.json'
path.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:result[k] for k in ('train_lemmas','heldout_lemmas','lemma_overlap','semantic_understanding_claimed')}),flush=True)
