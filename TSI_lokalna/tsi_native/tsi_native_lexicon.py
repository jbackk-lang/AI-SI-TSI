"""Read-only lexical input shared with the predecessor; never produces replies."""
import json,re,sqlite3
from pathlib import Path

class NativeLexicon:
    def __init__(self,dictionary,network,morphology=None,word_shelf=None):
        self.dictionary=Path(dictionary).resolve();self.network=Path(network).resolve()
        if not self.dictionary.is_file() or not self.network.is_file():raise FileNotFoundError('Lexical prerequisites are not available')
        self.morphology=morphology
        self.word_memory=None
        if word_shelf is not None:
            from tsi_word_memory import WordMemory
            self.word_memory=WordMemory(self.dictionary,self.network,word_shelf)

    @staticmethod
    def _connect(path):return sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)

    def lookup(self,form):
        if not isinstance(form,str) or not re.fullmatch(r"[^\W\d_]+(?:[-'][^\W\d_]+)*",form,re.UNICODE):return []
        normal=form.casefold()
        with self._connect(self.dictionary) as db:
            # Preserve both direct senses and inflected alternatives: 'koty'
            # may name a subfamily or be a plural form of 'kot'.
            ids={r[0] for r in db.execute('SELECT id FROM entries WHERE normal=?',(normal,))}
            ids.update(r[0] for r in db.execute('SELECT entry FROM forms WHERE form=?',(normal,)))
            entries=[(identifier,db.execute('SELECT word,pos,senses,source FROM entries WHERE id=?',(identifier,)).fetchone()) for identifier in sorted(ids)]
        rows=[]
        with self._connect(self.network) as graph:
            for identifier,entry in entries:
                if entry is None:continue
                word,pos,senses,source=entry
                branches=[]
                for sid,key,detail in graph.execute('SELECT id,sense_key,detail FROM senses WHERE lexeme=?',(identifier,)):
                    sense=json.loads(detail)
                    edges=[dict(kind=k,target=t) for k,t in graph.execute('SELECT kind,target FROM edges WHERE lexeme=? AND sense_key=?',(identifier,key))]
                    branches.append(dict(id=sid,glosses=sense.get('glosses',[]),edges=edges))
                rows.append(dict(form=form,lemma=word,pos=pos,entry_id=identifier,senses=json.loads(senses),branches=branches,source=source))
        return rows

    def matrix(self,text):
        tokens=[]
        for match in re.finditer(r"[^\W\d_]+(?:[-'][^\W\d_]+)*",text,re.UNICODE):
            rows=self.lookup(match[0])
            tokens.append(dict(form=match[0],start=match.start(),end=match.end(),known=bool(rows),analyses=rows,
                morphology=self.morphology.lookup(match[0]) if self.morphology else []))
        return dict(schema='tsi.native.lexical-input/1',tokens=tokens,ambiguity_preserved=True,
            task_answer_generated=False,weights_modified=False)

    def prepare(self,text,max_bytes=1022,request=None,profile='default',topic='general'):
        """Bounded evidence for a neural encoder; raw user text is never truncated."""
        if request is not None:
            if self.word_memory is None:raise ValueError('Word-memory shelf is not configured')
            return self.word_memory.prepare(text,request,max_bytes,profile,topic)
        from tsi_lexical_wire import prepare_lexical_input
        pending=[];unknown=[];morphology=[]
        forms=list(dict.fromkeys(re.findall(r"[^\W\d_]+(?:[-'][^\W\d_]+)*",text,re.UNICODE)))
        for form in forms:
            analyses=self.morphology.lookup(form) if self.morphology else []
            morphology.append(dict(form=form,analyses=analyses))
            if self.word_memory is not None:
                # Automatic enrichment now sees the same profile/topic-selected
                # new words as explicit dictionary requests.
                records=self.word_memory.lookup(form,profile,topic)['records']
            else:
                records=[dict(id=b['id'],word=r['lemma'],form=form,pos=r['pos'],
                              glosses=b['glosses'],source=r['source'],kind='dictionary')
                         for r in self.lookup(form) for b in r['branches']]
            records=[dict(r,form=form) for r in records]
            represented={r['word'] for r in records}
            for analysis in analyses:
                lemma=analysis.get('lemma')
                if analysis.get('known') and lemma not in represented:
                    records.append(dict(id='morph:'+form+':'+lemma,word=lemma,form=form,
                        pos=analysis.get('pos'),glosses=[],source='Morfeusz/SGJP',kind='morphology'))
                    represented.add(lemma)
            for record in records:
                record['morphology']=[a for a in analyses if a.get('known') and a.get('lemma')==record['word']]
            if not records:unknown.append(form)
            pending.append(records)
        records=[items[i] for i in range(max(map(len,pending),default=0)) for items in pending if i<len(items)]
        prepared=prepare_lexical_input(text,records,max_bytes)
        return {**prepared,'evidence':[dict(form=r['form'],lemma=r['word'],pos=r.get('pos'),
                    sense_id=r['id'],source=r['source'],kind=r.get('kind','dictionary'))
                    for r in prepared['included_records']],
                'unknown':unknown,'morphology':morphology,
                'omitted_senses':len(prepared['omitted_record_ids'])}

    def stats(self):
        with self._connect(self.dictionary) as db:
            result=dict(entries=db.execute('SELECT count(*) FROM entries').fetchone()[0],
                words=db.execute('SELECT count(distinct normal) FROM entries').fetchone()[0],forms=db.execute('SELECT count(*) FROM forms').fetchone()[0])
        with self._connect(self.network) as db:
            result.update(senses=db.execute('SELECT count(*) FROM senses').fetchone()[0],edges=db.execute('SELECT count(*) FROM edges').fetchone()[0])
        return result
