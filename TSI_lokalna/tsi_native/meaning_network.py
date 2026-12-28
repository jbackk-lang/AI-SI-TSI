"""Sense-scoped lexical graph. Returns branches and provenance, never task answers."""
from pathlib import Path
from contextlib import closing
import json,re,sqlite3

class MeaningNetwork:
 def __init__(self,root,network_path=None,forms_path=None):
  self.root=Path(root);self.path=Path(network_path) if network_path else self.root/'data/meaning_network/network.sqlite';self.forms=Path(forms_path) if forms_path else self.root/'data/offline_dictionary/dictionary.sqlite'
 def lookup(self,word):
  if not self.path.exists():return []
  normal=word.strip().casefold();ids=[]
  with closing(sqlite3.connect(self.path.as_uri()+'?mode=ro',uri=True)) as db:
   ids=[r[0] for r in db.execute('SELECT id FROM lexemes WHERE normal=?',(normal,))]
   if self.forms.exists():
    with closing(sqlite3.connect(self.forms.as_uri()+'?mode=ro',uri=True)) as source:
     ids=sorted(set(ids)|{r[0] for r in source.execute('SELECT distinct entry FROM forms WHERE form=?',(normal,))})
   result=[]
   for identifier in ids:
    lexeme=db.execute('SELECT word,pos,source FROM lexemes WHERE id=?',(identifier,)).fetchone()
    if not lexeme:continue
    for sid,key,detail in db.execute('SELECT id,sense_key,detail FROM senses WHERE lexeme=?',(identifier,)):
     sense=json.loads(detail);edges=[]
     for kind,target,metadata in db.execute('SELECT kind,target,detail FROM edges WHERE lexeme=? AND sense_key=?',(identifier,key)):
      edges.append(dict(kind=kind,target=target,metadata=json.loads(metadata)))
     result.append(dict(id=str(sid),lexeme_id=identifier,word=lexeme[0],pos=lexeme[1],sense_key=key,
      glosses=sense.get('glosses',[]),topics=sense.get('topics',[]),tags=sense.get('tags',[]),
      examples=sense.get('examples',[]),edges=edges,source=lexeme[2],
      path=[dict(kind='form',value=word),dict(kind='lexeme',id=identifier,value=lexeme[0]),
       dict(kind='part_of_speech',value=lexeme[1]),dict(kind='sense',id=sid,value=key),
       dict(kind='source',value=lexeme[2])]))
  return result
 def propose(self,word,context,morphology=None):
  candidates=self.lookup(word)
  def terms(text):
   tokens=re.findall(r'[^\W\d_]+',text.casefold(),re.UNICODE);values=set()
   for token in tokens:
    if len(token)<3:continue
    if morphology:
     values.update(row['lemma'].casefold() for row in morphology.lookup(token) if row.get('lemma') and row.get('kind') in ('subst','depr','adj','adv','inf','fin','praet'))
    else:values.add(token)
   return values
  context_terms=terms(context)-terms(word);ranked=[]
  for branch in candidates:
   definition=terms(' '.join(branch['glosses']));examples=terms(' '.join(e.get('text','') for e in branch['examples']))
   related=terms(' '.join(e['target'] for e in branch['edges'] if e['kind'] in ('synonyms','hypernyms','hyponyms')))
   evidence=sorted(context_terms&(definition|examples|related))
   score=4*len(context_terms&definition)+2*len(context_terms&examples)+len(context_terms&related)
   ranked.append(dict(branch,activation=score,context_evidence=evidence))
  ranked.sort(key=lambda row:(-row['activation'],int(row['id'])))
  # Activation guides a question; it is not a truth probability or an answer.
  return dict(word=word,candidates=ranked,meaning_known=bool(ranked),
   needs_clarification=not ranked or len(ranked)>1,automatic_sense_selection=False,
   suggested_sense=ranked[0]['id'] if ranked and ranked[0]['activation']>0 and (len(ranked)==1 or ranked[0]['activation']>ranked[1]['activation']) else None,
   source_grounded=True,task_answer_generated=False)
