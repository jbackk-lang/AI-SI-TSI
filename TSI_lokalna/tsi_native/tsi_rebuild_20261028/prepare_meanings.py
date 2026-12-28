"""Prepare exact short source definitions, split by lemma before training."""
import hashlib
import json
from pathlib import Path
import sqlite3


def make_example(record,requested,reverse=False):
    values=dict(slowo=record['word'],znaczenie=record['definition'])
    order=('znaczenie','slowo') if reverse else ('slowo','znaczenie')
    text='';starts={}
    for key in order:
        prefix=key+'=';starts[key]=len(text.encode())+len(prefix.encode())+1
        text+=prefix+values[key]+';'
    text+='?'+requested+'='
    answer=values[requested];start=starts[requested]
    assert text.encode()[start-1:start-1+len(answer.encode())].decode()==answer
    return dict(text=text,answer=answer,start=start,requested=requested,values=values,order=list(order),
                entry_id=record['entry_id'],sense_index=record['sense_index'],source=record['source'])


def build(root):
    config=json.loads((root/'data/native_lexical_sources.json').read_text(encoding='utf-8'))
    chosen={};skipped=0
    with sqlite3.connect(Path(config['dictionary']).resolve().as_uri()+'?mode=ro',uri=True) as db:
        for identifier,word,raw,source in db.execute('SELECT id,word,senses,source FROM entries ORDER BY id'):
            if word.casefold() in chosen or len(word.encode())>16 or any(c in word for c in ';=?\n\r'):continue
            senses=json.loads(raw)
            if not isinstance(senses,list):continue
            found=None
            for index,sense in enumerate(senses):
                for gloss in sense.get('glosses',[]):
                    if not isinstance(gloss,str):continue
                    gloss=gloss.strip()
                    if not 8<=len(gloss.encode())<=36 or ' ' not in gloss:continue
                    if any(c in gloss for c in ';=?\n\r'):continue
                    if gloss.casefold().startswith(('zob.','aspekt ','forma ','odmiana ','liczba mnoga od','alternatywna pisownia')):continue
                    record=dict(word=word,definition=gloss,entry_id=identifier,sense_index=index,source=source)
                    examples=[make_example(record,key,reverse) for key in ('slowo','znaczenie') for reverse in (False,True)]
                    if any(len(r['text'].encode())+2>=96 for r in examples):skipped+=1;continue
                    found=record;break
                if found:break
            if found:chosen[word.casefold()]=found
    records=sorted(chosen.values(),key=lambda r:hashlib.sha256(r['word'].casefold().encode()).hexdigest())
    if len(records)<80:raise ValueError(f'Only {len(records)} eligible source definitions; inspect before training')
    validation=records[:24];test=records[24:48];train=records[48:304]
    assert not {r['word'].casefold() for r in train}&{r['word'].casefold() for r in validation+test}
    data=dict(train=train,validation=validation,test=test,eligible_records=len(records),
              skipped_context=skipped,source='local dictionary, exact glosses; no truncation',
              scope='one explicit short sense per lemma, not sense disambiguation')
    path=Path(__file__).parent/'meaning_records.json'
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(eligible=len(records),train=len(train),validation=len(validation),test=len(test),
        examples=[dict(word=r['word'],definition=r['definition']) for r in records[:3]]),ensure_ascii=False))
    return data


if __name__=='__main__':build(Path(__file__).resolve().parent.parent)
