"""TSI's own read-only inflection lexicon; Python/SQLite only, no native engine."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path


def grammatical_features(tag):
    parts=tag.split(':');pos=parts[0];result={'pos':pos}
    if pos in ('subst','depr','adj') and len(parts)>=4:
        result.update(number=parts[1],case=parts[2],gender=parts[3])
        if pos=='adj' and len(parts)>4:result['degree']=parts[4]
        if pos in ('subst','depr') and len(parts)>4:result['collectivity']=parts[4]
    elif pos=='num' and len(parts)>=5:
        result.update(number=parts[1],case=parts[2],gender=parts[3],accommodation=parts[4])
        result['collectivity']=parts[5] if len(parts)>5 else 'ncol'
    elif pos in ('fin','bedzie','impt','aglt') and len(parts)>=4:
        result.update(number=parts[1],person={'pri':'1','sec':'2','ter':'3'}.get(parts[2],parts[2]),aspect=parts[3])
        if pos=='bedzie' or (pos=='fin' and parts[3]=='perf'):result['tense']='future'
        elif pos=='fin' and parts[3]=='imperf':result['tense']='present'
        if pos=='impt':result['mood']='imperative'
        if pos=='aglt' and len(parts)>4:result['vocalic']=parts[4]
    elif pos=='praet' and len(parts)>=4:
        result.update(number=parts[1],gender=parts[2],aspect=parts[3],tense='past')
        if len(parts)>4:result['agglutination']=parts[4]
    elif pos=='inf' and len(parts)>1:result['aspect']=parts[1]
    elif pos=='adv' and len(parts)>1:result['degree']=parts[1]
    elif pos in ('ppron12','ppron3') and len(parts)>=5:
        result.update(number=parts[1],case=parts[2],gender=parts[3],person={'pri':'1','sec':'2','ter':'3'}.get(parts[4],parts[4]))
        if len(parts)>5:result['accent']=parts[5]
        if len(parts)>6:result['prepositional']=parts[6]
    elif pos=='siebie' and len(parts)>1:result['case']=parts[1]
    return result


class InflectionLexicon:
    FEATURES={'pos','number','case','gender','person','aspect','tense','degree','mood','accent','prepositional','collectivity','accommodation','vocalic','agglutination'}

    def __init__(self,path=None):
        self.path=Path(path) if path else Path(__file__).parent/'data/inflections/forms.sqlite'
        self.path=self.path.resolve()
        if not self.path.is_file():raise FileNotFoundError('Local TSI inflection dictionary has not been built')

    def _connect(self):return sqlite3.connect(self.path.as_uri()+'?mode=ro',uri=True)

    def lookup(self,lemma,lexeme=None,**features):
        if not isinstance(lemma,str) or not lemma:raise ValueError('Lemma required')
        if set(features)-self.FEATURES:raise ValueError('Unknown grammatical feature')
        query='SELECT lemma,lexeme,form,tag,features,names,labels FROM forms WHERE lemma_key=?';args=[lemma.casefold()]
        if lexeme is not None:query+=' AND lexeme=?';args.append(lexeme)
        if 'pos' in features:query+=' AND pos=?';args.append(str(features['pos']))
        rows=[]
        with closing(self._connect()) as db:
            for lemma_name,lexeme_id,form,tag,raw,names,labels in db.execute(query+' ORDER BY lexeme,form,tag',args):
                parsed={**json.loads(raw),**grammatical_features(tag)}
                if all(parsed.get(k)==str(v) for k,v in features.items()):
                    rows.append(dict(lemma=lemma_name,lexeme=lexeme_id,form=form,tag=tag,features=parsed,
                        names=json.loads(names),labels=json.loads(labels),source='SGJP inflection data, local TSI database'))
        return rows

    def select(self,lemma,lexeme=None,**features):
        rows=self.lookup(lemma,lexeme,**features)
        forms=sorted({r['form'] for r in rows});lexemes={r['lexeme'] for r in rows}
        status='selected' if len(forms)==1 and len(lexemes)==1 else 'ambiguous' if rows else 'not_found'
        return dict(status=status,form=forms[0] if status=='selected' else None,lemma=lemma,
            requested_features=features,candidates=rows,native_engine_used=False)

    def analyse(self,form):
        if not isinstance(form,str) or not form:raise ValueError('Form required')
        with closing(self._connect()) as db:
            rows=db.execute('SELECT DISTINCT lemma,lexeme,form,tag,features FROM forms WHERE form_key=? ORDER BY lemma,lexeme,tag',(form.casefold(),)).fetchall()
        return [dict(lemma=a,lexeme=b,form=c,tag=d,features={**json.loads(e),**grammatical_features(d)}) for a,b,c,d,e in rows]

    def stats(self):
        with closing(self._connect()) as db:return dict(db.execute('SELECT key,value FROM metadata'))
