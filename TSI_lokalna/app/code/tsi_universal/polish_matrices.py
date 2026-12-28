"""Polish feature matrices backed by shared TSI entries and Morfeusz/SGJP.
All alternative analyses are retained; a morphology row is not a semantic decision.
"""
from pathlib import Path
from functools import lru_cache
import re,sys,unicodedata,json
CASES=('nom','gen','dat','acc','inst','loc','voc')
CASE_LABELS=dict(zip(CASES,['mianownik','dopełniacz','celownik','biernik','narzędnik','miejscownik','wołacz']))
SLOTS={
 'subst':('number','case','gender'),'depr':('number','case','gender'),
 'adj':('number','case','gender','degree'),'num':('number','case','gender','accommodation'),
 'ppron12':('number','case','gender','person'),'ppron3':('number','case','gender','person','accent','prepositional'),
 'siebie':('case',),'fin':('number','person','aspect'),'bedzie':('number','person','aspect'),
 'praet':('number','gender','aspect','agglutination'),'impt':('number','person','aspect'),
 'imps':('aspect',),'inf':('aspect',),'pcon':('aspect',),'pant':('aspect',),
 'ger':('number','case','gender','aspect','negation'),'pact':('number','case','gender','aspect','negation'),
 'ppas':('number','case','gender','aspect','negation'),'adv':('degree',),'prep':('case','vocalic'),'winien':('number','gender','aspect')}
POS={'subst':'noun','depr':'noun','adj':'adjective','adja':'adjective','adjd':'adjective','num':'numeral','ppron12':'pronoun','ppron3':'pronoun','siebie':'pronoun','fin':'verb','bedzie':'verb','praet':'verb','impt':'verb','imps':'verb','inf':'verb','pcon':'participle','pant':'participle','ger':'verbal_noun','pact':'participle','ppas':'participle','adv':'adverb','prep':'preposition','conj':'conjunction','comp':'conjunction','part':'particle','qub':'particle','interj':'interjection','interp':'punctuation','brev':'abbreviation'}
class PolishMatrices:
 def __init__(self,root=None,shared=None):
  self.root=Path(root) if root else Path(__file__).parent;self.shared=shared;self._engine=None
  from grammar_matrices import GrammarMatrices
  self.grammar=GrammarMatrices()
 def engine(self):
  if self._engine is None:
   modulepath=str(self.root/'modules')
   if modulepath not in sys.path:sys.path.insert(0,modulepath)
   import morfeusz2
   self._engine=morfeusz2.Morfeusz(expand_tags=True)
  return self._engine
 @lru_cache(maxsize=4096)
 def _rows(self,word):
  results=[]
  for start,end,item in self.engine().analyse(unicodedata.normalize('NFC',word)):
   orth,lemma,tag,names,qualifiers=item
   if start!=0 or end!=1:continue # Multi-segment analyses require graph-level disambiguation.
   values=tag.split(':');kind=values[0]
   row=dict(form=orth,lemma=lemma.split(':',1)[0],lexeme=lemma,pos=POS.get(kind,kind),tag=tag,kind=kind,source='Morfeusz/SGJP',names=names,qualifiers=qualifiers,known=kind!='ign')
   for name,value in zip(SLOTS.get(kind,()),values[1:]):row[name]=value
   if kind in ('fin','bedzie'):row.update(mood='indicative',tense='future' if kind=='bedzie' or row.get('aspect')=='perf' else 'present')
   elif kind=='praet':row.update(mood='indicative',tense='past')
   elif kind=='impt':row.update(mood='imperative')
   elif kind in ('inf','pcon','pant','ger','pact','ppas'):row['mood']='nonfinite'
   results.append(row)
  if self.shared:
   for entry in self.shared.lookup(word):
    row=dict(entry,source='TSI shared matrix',known=True);row['kind']=row['pos'];row['case']='inst' if row.get('case')=='ins' else row.get('case');results.append(row)
  return results
 def lookup(self,word):return [dict(row) for row in self._rows(word)]
 def matrix(self,text):
  tokens=[];rows=[]
  for match in list(re.finditer(r'[^\W\d_]+|\d+(?:[.,]\d+)?|[^\w\s]',text,re.UNICODE))[:250]:
   analyses=self.lookup(match[0]);tokens.append(dict(text=match[0],start=match.start(),end=match.end(),analyses=analyses))
   for analysis in analyses:rows.append(dict(analysis,token_index=len(tokens)-1))
  columns=sorted({key+':'+str(row[key]) for row in rows for key in ('pos','case','gender','number','person','mood','tense','aspect','degree') if row.get(key)})
  values=[[int(column.split(':',1)[1]==str(row.get(column.split(':',1)[0],''))) for column in columns] for row in rows]
  return dict(schema='tsi.polish.morphology/1',tokens=tokens,columns=columns,rows=rows,matrix=values,case_columns=list(CASES),case_matrix=[[int(row.get('case')==case) for case in CASES] for row in rows],ambiguity_retained=True,sources=['shared TSI matrix','Morfeusz/SGJP'],complete_grammar=False)
 def generate(self,lemma):
  result=[]
  for item in self.engine().generate(lemma):
   form,base,tag,names,qualifiers=item;result.append(dict(form=form,lemma=base,tag=tag,names=names,qualifiers=qualifiers))
  return list({(row['form'],row['tag']):row for row in result}.values())[:400]
 def noun_options(self,phrase,case):
  # Initial syntax layer: a noun with agreeing adjective modifiers; no guessed noun-noun dependencies.
  tokens=re.findall(r'[^\W\d_]+',phrase,re.UNICODE)
  if not tokens:return []
  options=[]
  for head_i,token in enumerate(tokens):
   for row in self.lookup(token):
    if row.get('pos')!='noun' or not self.grammar.case_allows(row.get('case'),case):continue
    modifiers=[]
    for i,modifier in enumerate(tokens):
     if i==head_i:continue
     compatible=[a for a in self.lookup(modifier) if a.get('pos')=='adjective' and self.grammar.agreement(a,row)['compatible']]
     if not compatible:break
     meanings={(a['lemma'],a.get('degree','pos')) for a in compatible}
     if len(meanings)!=1:break
     modifiers.extend(sorted(meanings))
    else:options.append(row|{'surface':phrase,'head_surface':token,'modifiers':modifiers})
  preferred=[row for row in options if any(label in ('imię','nazwisko','nazwa_geograficzna') for label in row.get('names',[]))]
  if phrase[:1].isupper() and preferred:options=preferred
  unique={ (row['lemma'],row.get('number'),row.get('gender')):row for row in options}
  return list(unique.values())

FEATURE_LABELS={'number':'liczba','case':'przypadek','gender':'rodzaj','person':'osoba','aspect':'aspekt','degree':'stopień'}
VALUE_LABELS={'sg':'pojedyncza','pl':'mnoga','nom':'mianownik','gen':'dopełniacz','dat':'celownik','acc':'biernik','inst':'narzędnik','loc':'miejscownik','voc':'wołacz','f':'żeński','n':'nijaki','m1':'męskoosobowy','m2':'męskożywotny','m3':'męskorzeczowy','pri':'pierwsza','sec':'druga','ter':'trzecia','perf':'dokonany','imperf':'niedokonany','pos':'równy','com':'wyższy','sup':'najwyższy'}
def describe_tag(tag):
 parts=tag.split(':');features=[]
 for key,value in zip(SLOTS.get(parts[0],()),parts[1:]):
  if key in FEATURE_LABELS:features.append(FEATURE_LABELS[key]+': '+VALUE_LABELS.get(value,value))
 return ', '.join(features) or POS.get(parts[0],parts[0])
