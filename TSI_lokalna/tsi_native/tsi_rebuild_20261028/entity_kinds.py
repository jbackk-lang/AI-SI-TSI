"""Conservative entity-kind evidence from local morphology and lexical senses."""
import re
from pathlib import Path
import json
from meaning_network import MeaningNetwork

class EntityKinds:
 def __init__(self,lexicon,rules):
  self.lexicon=lexicon;self.rules=rules;self.cache={}
  config=json.loads((Path(__file__).parent.parent/'data/native_lexical_sources.json').read_text(encoding='utf-8'))
  self.network=MeaningNetwork(Path(__file__).parent.parent,network_path=config['network'],forms_path=config['dictionary'])
 def word(self,lemma,visited=()):
  if lemma in self.rules['human_heads']:return 'person',[dict(kind='semantic_anchor',value=lemma)]
  if lemma in self.rules['other_heads']:return 'other',[dict(kind='semantic_anchor',value=lemma)]
  if lemma in visited or len(visited)>=4:return 'unknown',[]
  if lemma in self.cache:return self.cache[lemma]
  branches=self.network.lookup(lemma);kinds=[];evidence=[]
  for branch in branches:
   branch_kinds=set()
   for gloss in branch['glosses']:
    # The nominal head is evidence about this sense, never a whole answer.
    head=None
    for token in re.findall(r'[^\W\d_]+',gloss):
     nouns=[r for r in self.lexicon.analyse(token) if r['features'].get('pos')=='subst']
     if nouns:
      candidates={r['lemma'] for r in nouns}
      if len(candidates)==1:head=next(iter(candidates))
      break
    if head:
     kind,path=self.word(head,visited+(lemma,));branch_kinds.add(kind)
     evidence.append(dict(word=lemma,sense=branch['id'],source=branch['source'],head=head,kind=kind,path=path))
   for edge in branch['edges']:
    if edge['kind']=='hypernyms':
     kind,path=self.word(edge['target'],visited+(lemma,));branch_kinds.add(kind)
     evidence.append(dict(word=lemma,sense=branch['id'],source=branch['source'],hypernym=edge['target'],kind=kind,path=path))
   known=branch_kinds-{'unknown'}
   kinds.append(next(iter(known)) if len(known)==1 else 'unknown')
  distinct=set(kinds);kind=next(iter(distinct)) if branches and len(distinct)==1 and 'unknown' not in distinct else 'unknown'
  result=(kind,evidence);self.cache[lemma]=result;return result
 def classify(self,spec):
  rows=[r for r in self.lexicon.analyse(spec['form']) if r['features'].get('pos')=='subst' and all(r['features'].get(k)==v for k,v in dict(number=spec['number'],gender=spec['gender'],case='nom').items())]
  full=[]
  for row in rows:full+=self.lexicon.lookup(row['lemma'],lexeme=row['lexeme'],pos='subst',case='nom',number=spec['number'])
  if spec['gender']=='m1' or any('imię' in r.get('names',[]) or 'nazwisko' in r.get('names',[]) for r in full):return dict(kind='person',evidence=[dict(source='SGJP',lexemes=sorted({r['lexeme'] for r in full}),rule='personal_name_or_personal_masculine')])
  if spec['gender'] in ('m2','m3'):return dict(kind='other',evidence=[dict(source='SGJP',rule='nonpersonal_masculine')])
  results=[self.word(lemma) for lemma in sorted({r['lemma'] for r in rows})];kinds={r[0] for r in results}
  return dict(kind=next(iter(kinds)) if len(kinds)==1 else 'unknown',evidence=[e for kind,path in results for e in path])
