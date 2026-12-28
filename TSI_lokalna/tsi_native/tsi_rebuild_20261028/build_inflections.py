"""One-time native-engine export; deployed queries use only inflections.py."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
from .inflections import grammatical_features
from .snapshots import _json


NOTICE='''SGJP inflectional data: Zygmunt Saloni, Włodzimierz Gruszczyński, Marcin Woliński, Robert Wołosz, Danuta Skowrońska.
Morfeusz 2: Institute of Computer Science, Polish Academy of Sciences. Copyright 2014–2026.
Source and license: https://morfeusz.sgjp.pl/doc/license/en
The program and contained linguistic data are distributed under the 2-clause BSD license.

Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met:
1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.
2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided with the distribution.
THIS SOFTWARE IS PROVIDED BY COPYRIGHT HOLDERS “AS IS” AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL COPYRIGHT HOLDERS OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
'''


def main():
    p=argparse.ArgumentParser();p.add_argument('--seconds',type=int,default=180);args=p.parse_args()
    if not 1<=args.seconds<=600:raise ValueError('Bounded export required')
    root=Path(__file__).parent;out=root/'data/inflections';out.mkdir(parents=True,exist_ok=True)
    target=out/'forms.sqlite';pending=out/'forms.building.sqlite'
    if target.exists() or pending.exists():raise ValueError('Existing inflection database is preserved; use a new explicit export location')
    config=json.loads((root.parent/'data/native_lexical_sources.json').read_text(encoding='utf-8'))
    native=Path(config['morphology_runtime']).resolve()
    dll_handle=os.add_dll_directory(str(native)) if os.name=='nt' else None
    sys.path.insert(0,str(native));import morfeusz2
    generator=morfeusz2.Morfeusz(expand_tags=True)
    with sqlite3.connect(Path(config['dictionary']).resolve().as_uri()+'?mode=ro',uri=True) as seed:
        words=[r[0] for r in seed.execute('SELECT DISTINCT word FROM entries ORDER BY id')]
    started=time.monotonic();processed=known=rows_count=0;errors=[]
    with sqlite3.connect(pending) as db:
        db.executescript('''CREATE TABLE forms(lemma TEXT,lemma_key TEXT,lexeme TEXT,form TEXT,form_key TEXT,tag TEXT,pos TEXT,features TEXT,names TEXT,labels TEXT);
CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);''')
        for word in words:
            if time.monotonic()-started>args.seconds:break
            processed+=1
            if any(c.isspace() for c in word):continue
            try:generated=generator.generate(word)
            except RuntimeError as error:
                errors.append(dict(lemma=word,error=str(error)));continue
            if generated:known+=1
            unique=set()
            for form,lexeme,tag,names,labels in generated:
                identity=(lexeme,form,tag,json.dumps(names,ensure_ascii=False),json.dumps(labels,ensure_ascii=False))
                if identity in unique:continue
                unique.add(identity);features=grammatical_features(tag)
                db.execute('INSERT INTO forms VALUES(?,?,?,?,?,?,?,?,?,?)',(word,word.casefold(),lexeme,form,form.casefold(),tag,features['pos'],json.dumps(features,ensure_ascii=False),identity[3],identity[4]));rows_count+=1
            if processed%1000==0:
                db.commit();_json(out/'build-status.json',dict(state='building',processed=processed,total_seeds=len(words),lemmas=known,rows=rows_count,seconds=round(time.monotonic()-started,1)))
        db.executescript('CREATE INDEX lemma_features ON forms(lemma_key,pos); CREATE INDEX reverse_forms ON forms(form_key);')
        meta=dict(format='tsi.inflection-lexicon/1',source='SGJP via one-time local export',license='BSD-2-Clause',
            license_url='https://morfeusz.sgjp.pl/doc/license/en',seed_count=str(len(words)),processed_seeds=str(processed),
            lemma_count=str(known),row_count=str(rows_count),complete_seed_pass=str(processed==len(words)),runtime_native_dependency='none')
        db.executemany('INSERT INTO metadata VALUES(?,?)',meta.items());db.commit()
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise RuntimeError('Inflection database integrity failed')
    # sqlite3's context manager commits but does not close the connection.
    # Windows requires the file handle to be closed before atomic publication.
    db.close()
    pending.replace(target);(out/'NOTICE.txt').write_text(NOTICE,encoding='utf-8')
    _json(out/'manifest.json',dict(**meta,bytes=target.stat().st_size,sha256=hashlib.sha256(target.read_bytes()).hexdigest(),errors=errors,seconds=round(time.monotonic()-started,1)))
    _json(out/'build-status.json',dict(state='finished',processed=processed,total_seeds=len(words),lemmas=known,rows=rows_count,seconds=round(time.monotonic()-started,1)))
    print(json.dumps(dict(processed=processed,lemmas=known,rows=rows_count,bytes=target.stat().st_size,complete=processed==len(words)),ensure_ascii=False))


if __name__=='__main__':main()
