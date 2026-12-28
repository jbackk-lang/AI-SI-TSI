from pathlib import Path
import hashlib,json,sqlite3,time,unicodedata
W=Path(__file__).resolve().parent;R=W/'data/entry_lexicon';R.mkdir(parents=True,exist_ok=True)
source_path=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/data/offline_dictionary/dictionary.sqlite')))
target=R/'forms.sqlite';assert not target.exists(),'Keep existing lexical snapshot'
source=sqlite3.connect(source_path.as_uri()+'?mode=ro',uri=True);out=sqlite3.connect(target)
out.execute('CREATE TABLE forms(form TEXT,lemma TEXT,pos TEXT,PRIMARY KEY(form,lemma,pos)) WITHOUT ROWID')
out.execute('CREATE TABLE heads(lemma TEXT,pos TEXT,PRIMARY KEY(lemma,pos)) WITHOUT ROWID')
normalize=lambda s:unicodedata.normalize('NFC',s).casefold()
started=time.monotonic();cursor=source.execute('SELECT f.form,e.normal,e.pos FROM forms f JOIN entries e ON e.id=f.entry')
while True:
    batch=cursor.fetchmany(10000)
    if not batch:break
    out.executemany('INSERT OR IGNORE INTO forms VALUES(?,?,?)',[(normalize(f),normalize(l),p or '') for f,l,p in batch if f and l])
out.executemany('INSERT OR IGNORE INTO heads VALUES(?,?)',[(normalize(l),p or '') for l,p in source.execute('SELECT normal,pos FROM entries') if l])
out.execute('CREATE INDEX by_lemma ON forms(lemma)');out.commit()
result=dict(source='Existing complete TSI offline dictionary; Wiktionary/Kaikki-derived data',forms=out.execute('SELECT count(*) FROM forms').fetchone()[0],headwords=out.execute('SELECT count(*) FROM heads').fetchone()[0],ambiguities_retained=True,surface_form_always_retained=True,bytes=target.stat().st_size,sha256=hashlib.sha256(target.read_bytes()).hexdigest(),seconds=round(time.monotonic()-started,1),production_changed=False)
result['lemma_pos_entries']=result['headwords'];result['headwords']=out.execute('SELECT count(DISTINCT lemma) FROM heads').fetchone()[0]
result['source_manifest']=json.loads((source_path.parent/'manifest.json').read_text(encoding='utf-8'))
(R/'provenance.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');out.close();source.close();print(json.dumps(result),flush=True)
