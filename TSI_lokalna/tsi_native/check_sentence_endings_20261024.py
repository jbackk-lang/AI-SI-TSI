"""Segmentation, exact tokenizer round trips, and actual neural stop traces."""
from pathlib import Path
import json,re,sys,torch
from sentence_boundaries import split_sentences,sentence_spans
from unified_conversation_runtime import load_variant,W,APP
R=W/'sentence-endings-20261024-v1';R.mkdir(exist_ok=True)
cases=[
 ('Dr. Jan daje Ewie klucz. Ewa dziękuje.',['Dr. Jan daje Ewie klucz.','Ewa dziękuje.']),
 ('Np. Ewa daje klucz Piotrowi. Potem wraca.',['Np. Ewa daje klucz Piotrowi.','Potem wraca.']),
 ('To np. klucz. Drugie zdanie.',['To np. klucz.','Drugie zdanie.']),
 ('Prof. Anna mówi. Ewa słucha.',['Prof. Anna mówi.','Ewa słucha.']),
 ('J. Kowalski idzie do domu. Potem wraca.',['J. Kowalski idzie do domu.','Potem wraca.']),
 ('Mieszka przy ul. Leśnej. Ma numer 7.',['Mieszka przy ul. Leśnej.','Ma numer 7.']),
 ('Zobacz str. 5. Dalej jest przykład.',['Zobacz str. 5.','Dalej jest przykład.']),
 ('Spotkanie o godz. 12.30. Potem obiad.',['Spotkanie o godz. 12.30.','Potem obiad.']),
 ('Wynik to 2.75. Następny to 3,5.',['Wynik to 2.75.','Następny to 3,5.']),
 ('To m.in. Ewa i Anna. Potem Piotr.',['To m.in. Ewa i Anna.','Potem Piotr.']),
 ('Mamy klucze itd. Potem wracamy.',['Mamy klucze itd.','Potem wracamy.']),
 ('Mamy klucze itd. oraz list.',['Mamy klucze itd. oraz list.']),
 ('Dr. Smith arrived. He smiled.',['Dr. Smith arrived.','He smiled.']),
 ('This is e.g. a key. Another sentence.',['This is e.g. a key.','Another sentence.']),
 ('„To klucz.” Potem wróciła.',['„To klucz.”','Potem wróciła.']),
 ('Naprawdę?! Tak!',['Naprawdę?!','Tak!']),
 ('Czekam... Potem wracam.',['Czekam...','Potem wracam.']),
 ('Bez kropki na końcu',['Bez kropki na końcu']),
 ('Pierwszy wiersz\nDrugi wiersz',['Pierwszy wiersz','Drugi wiersz']),
 ('  Ewa daje klucz.  Piotr wraca.  ',['Ewa daje klucz.','Piotr wraca.']),
 ('Czy 2/7 to ułamek? Tak.',['Czy 2/7 to ułamek?','Tak.']),
 ('Wzór: x**2 + pi. Wynik: 4.',['Wzór: x**2 + pi.','Wynik: 4.']),
 ('https://example.org/test. Potem tekst.',['https://example.org/test.','Potem tekst.']),
 ('',[''])]
rows=[]
for text,expected in cases:
    if not text:expected=[]
    actual=split_sentences(text)
    preserved=re.sub(r'\s','',text)==re.sub(r'\s','',''.join(actual))
    rows.append(dict(text=text,expected=expected,actual=actual,correct=actual==expected and preserved,characters_preserved=preserved))
assert all(r['correct'] for r in rows),[r for r in rows if not r['correct']]
torch.set_num_threads(1);sys.path.append(str(APP))
variant,record=load_variant()
roundtrips=[]
for name,tok in [('source',variant.runtime.encoders._tokenizer),('generator',variant.runtime.tokenizer)]:
    for text in [r[0] for r in cases]+['Zażółć gęślą jaźń.','2/7 = 0,285714…','Końcówka: ę ą ś ź ż ć ń ł ó.']:
        encoded=tok.encode(text);decoded=tok.decode(encoded.ids)
        roundtrips.append(dict(tokenizer=name,text=text,decoded=decoded,exact=decoded==text))
traces=[]
for text in ['Cześć, jak się masz?','Dr. Jan przesunął spotkanie z godz. 10 na godz. 12. O której jest spotkanie?']:
    output=variant.runtime.answer(text,max_new_tokens=40,trace_tokens=True)
    traces.append(dict(input=text,output=output))
    print(json.dumps(traces[-1],ensure_ascii=False),flush=True)
prior=json.loads((W/'unified-conversation-20261024-v1/conversation.json').read_text(encoding='utf-8'))
report=dict(segmentation=dict(correct=sum(r['correct'] for r in rows),total=len(rows),cases=rows),
    token_roundtrip=dict(exact=sum(r['exact'] for r in roundtrips),total=len(roundtrips),rows=roundtrips),
    original_conversation_termination=dict(model_eos=sum(r['response']['unified_conversation']['generation']['ended_with_eos'] for r in prior),
        token_budget_truncation=sum(r['response']['unified_conversation']['generation']['truncated'] for r in prior),total=len(prior)),
    raw_neural_traces=traces,default_weights_changed=False)
(R/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(segmentation=f"{sum(r['correct'] for r in rows)}/{len(rows)}",roundtrip=f"{sum(r['exact'] for r in roundtrips)}/{len(roundtrips)}",termination=report['original_conversation_termination'])),flush=True)
