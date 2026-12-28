"""Joint source reading curriculum, exact everyday definitions from SQLite."""
import hashlib,json,random,sqlite3,time,sys
from pathlib import Path
import torch
import train_request_spans_20261029 as training
from tsi_rebuild_20261028.prepare_meanings import make_example
from tsi_rebuild_20261028.snapshots import _json

ROOT=Path(__file__).parent
WORDS='dom kot pies woda mleko chleb masło ser jajko sól cukier mąka ryż zupa rosół obiad śniadanie kolacja talerz łyżka widelec nóż garnek kubek stół krzesło łóżko okno drzwi ściana podłoga dach pokój kuchnia łazienka ogród szkoła praca sklep droga ulica samochód rower pociąg autobus but kurtka koszula czapka ręka noga głowa oko ucho nos usta ząb włosy matka ojciec brat siostra dziecko rodzina przyjaciel człowiek chłopiec dziewczynka dzień noc rano wieczór tydzień miesiąc rok godzina minuta zegar książka list gazeta papier ołówek telefon komputer pieniądz cena zakup rachunek światło ogień ziemia powietrze deszcz śnieg wiatr słońce drzewo kwiat trawa las rzeka jezioro morze góra zwierzę ptak ryba owoc jabłko gruszka marchew cebula ziemniak mięso gotować czytać pisać mówić słuchać widzieć iść jeść pić spać pracować uczyć pomagać pytać szukać liczyć duży mały dobry zły ciepły zimny szybki wolny nowy stary blisko daleko tutaj tam dzisiaj jutro wczoraj zawsze nigdy'.split()

def curriculum():
    cfg=json.loads((ROOT/'data/native_lexical_sources.json').read_text(encoding='utf-8'));records=[]
    with sqlite3.connect(Path(cfg['dictionary']).as_uri()+'?mode=ro',uri=True) as db:
        for word in WORDS:
            selected=None
            for identifier,lemma,raw,source in db.execute('SELECT id,word,senses,source FROM entries WHERE normal=? ORDER BY id',(word,)):
                for sense_index,sense in enumerate(json.loads(raw)):
                    for gloss in sense.get('glosses',[]):
                        if not isinstance(gloss,str) or not 8<=len(gloss.encode())<=48 or ' ' not in gloss:continue
                        if any(c in gloss+lemma for c in ';=?\n\r'):continue
                        if gloss.casefold().startswith(('zob.','forma ','odmiana ','lm ','lm.','lp ','od:','aspekt ','liczba mnoga')):continue
                        candidate=dict(word=lemma,definition=gloss,entry_id=identifier,sense_index=sense_index,source=source)
                        examples=[make_example(candidate,k,r) for k in ('slowo','znaczenie') for r in (False,True)]
                        if max(len(e['text'].encode())+2 for e in examples)>=96:continue
                        selected=candidate;break
                    if selected:break
                if selected:break
            if selected:records.append(selected)
    records.sort(key=lambda r:hashlib.sha256(r['word'].encode()).hexdigest())
    if len(records)<32:raise RuntimeError('Not enough complete everyday dictionary records: '+str(len(records)))
    return dict(train=records[16:],validation=records[:8],test=records[8:16],eligible=len(records),
        source='exact SQLite senses; split by lemma; full definitions, no truncation')

DATA=curriculum()
def rows(rng,count,held=False):
    pool=DATA['validation'] if held else DATA['train']
    return [make_example(rng.choice(pool),('slowo','znaczenie')[i%2],bool(rng.randrange(2))) for i in range(count)]

@torch.no_grad()
def assess(model,cases):
    model.eval();started=time.monotonic();answers=[]
    for start in range(0,len(cases),6):
        batch=cases[start:start+6]
        generated=model.generate_many([r['text'] for r in batch],max_tokens=52,task='field')
        answers += [dict(input=r['text'],expected=r['answer'],requested=r['requested'],entry_id=r.get('entry_id'),topic=r.get('topic'),
            **o,exact=o['text']==r['answer'] and o['termination']=='model_eos') for r,o in zip(batch,generated)]
    return dict(exact=sum(r['exact'] for r in answers),total=len(answers),outputs=answers,seconds=time.monotonic()-started,
        by_role={role:dict(exact=sum(r['exact'] for r in answers if r['requested']==role),total=sum(r['requested']==role for r in answers)) for role in sorted({r['requested'] for r in answers})})

if __name__=='__main__':
    training.RUN='dictionary-fields-8m-20261101-1';training.STEPS=240;training.SECONDS=1200
    if '--boundary-correction' in sys.argv:
        training.RUN='dictionary-boundary-8m-20261101-1';training.STEPS=120;training.SECONDS=900
        training.FIELD_HINT_START=.9;training.FIELD_HINT_END=0.;training.EARLY_STOP_WEIGHT=.7;training.BASE_LR=.00006
    old_rows=training.rows;training.EXTRA_REPLAY=lambda rng:old_rows(rng,2)
    training.rows=rows;training.assess=assess
    if '--source-context' in sys.argv:
        from source_context_curriculum_20261101 import rows as context_rows
        definition_rows=rows
        training.RUN='source-context-8m-20261101-1';training.STEPS=120;training.SECONDS=900
        training.FIELD_HINT_START=.7;training.FIELD_HINT_END=0.;training.EARLY_STOP_WEIGHT=.5
        training.rows=context_rows
        training.EXTRA_REPLAY=lambda rng:definition_rows(rng,2)+old_rows(rng,2)
    _json(ROOT/'tsi_rebuild_20261028/daily_dictionary_curriculum_20261101.json',DATA)
    training.main()
