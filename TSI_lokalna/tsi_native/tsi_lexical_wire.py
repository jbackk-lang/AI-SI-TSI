"""One bounded, labelled lexical protocol for live retrieval and training.

Serializes evidence only; it neither selects a sense nor generates an answer.
Byte spans refer to the exact UTF-8 input before BOS is added by the model.
"""
import json

PROTOCOL='tsi.lexical-wire/1'
POS_NAMES={'noun':'rzeczownik','verb':'czasownik','adj':'przymiotnik',
           'adv':'przysłówek','pron':'zaimek','prep':'przyimek',
           'conj':'spójnik','particle':'partykuła','num':'liczebnik',
           'interj':'wykrzyknik'}

def dumps(value):
    return json.dumps(value,ensure_ascii=False,separators=(',',':'))

def serialize_record(record,include_meaning=True):
    value=dict(id=str(record['id']),slowo=record['word'],
               forma=record.get('form',record['word']),czesc_mowy=POS_NAMES.get(record.get('pos'),record.get('pos')),
               zrodlo=record.get('source'))
    if include_meaning:value['znaczenia']=record.get('glosses',[])[:1]
    if record.get('morphology'):value['odmiana']=record['morphology']
    return value

def field_spans(value,offset):
    # Build each field with the same encoder used for the complete JSON line.
    spans=[];prefix='{'
    for i,(key,item) in enumerate(value.items()):
        if i:prefix+=','
        prefix+=dumps(key)+':'
        if isinstance(item,str):
            start=offset+len(prefix.encode('utf-8'))+1
            spans.append(dict(field=key,text=item,byte_start=start,
                              byte_end=start+len(dumps(item)[1:-1].encode('utf-8')),
                              encoding='json_string_content'))
        prefix+=dumps(item)
    return spans

def prepare_lexical_input(question,records,max_bytes,include_meaning=True,field_order=None):
    if not isinstance(question,str) or type(max_bytes) is not int or max_bytes<1:
        raise ValueError('Invalid lexical input request')
    text='PYTANIE\n'+question+'\nSLOWNIK '+PROTOCOL+'\n'
    if len(text.encode('utf-8'))>max_bytes:raise ValueError('Question exceeds lexical input budget')
    included=[];omitted=[];spans=[];missing=[]
    for record in records:
        value=serialize_record(record,include_meaning)
        if field_order is not None:
            value={**{k:value[k] for k in field_order if k in value},
                   **{k:v for k,v in value.items() if k not in field_order}}
        line=dumps(value)+'\n'
        dropped=[]
        for optional in ('odmiana','znaczenia'):
            if len((text+line).encode('utf-8'))<=max_bytes:break
            if optional in value:
                del value[optional];dropped.append(optional)
                value['brak_pol']=dropped[:]
                line=dumps(value)+'\n'
        if len((text+line).encode('utf-8'))>max_bytes:
            omitted.append(str(record['id']));continue
        offset=len(text.encode('utf-8'))
        fields=field_spans(value,offset)
        word=next(s for s in fields if s['field']=='slowo')
        spans.append(dict(sense_id=str(record['id']),word=record['word'],
                          text=record['word'],field='SLOWO',word_byte_start=word['byte_start'],
                          word_byte_end=word['byte_end'],record_byte_start=offset,
                          record_byte_end=offset+len(line.encode('utf-8')),
                          fields=fields,coordinate_system='utf8_before_BOS'))
        if dropped:missing.append(dict(sense_id=str(record['id']),fields=dropped))
        text+=line;included.append(record)
    if records and not included:raise ValueError('No complete lexical record fits the input budget')
    return dict(text=text,protocol=PROTOCOL,included_records=included,
                omitted_record_ids=omitted,omitted_fields=missing,record_spans=spans,
                question_preserved=True,task_answer_generated=False)
