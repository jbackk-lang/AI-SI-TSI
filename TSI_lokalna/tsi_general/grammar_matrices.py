"""Integer matrices for Polish case government, role masks and agreement.
The controller supplies clause boundaries and scope; these matrices do not imply unrestricted linear language reasoning.
"""
from pathlib import Path
import json
CASES=['nom','gen','dat','acc','inst','loc','voc'];NUMBERS=['sg','pl'];GENDERS=['m1','m2','m3','f','n','m']
def vector(value,columns):return [int(value==column) for column in columns]
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def row_product(row,matrix):return [sum(row[i]*matrix[i][j] for i in range(len(row))) for j in range(len(matrix[0]))]
class GrammarMatrices:
 def __init__(self,data=None):
  if data is None:
   path=Path(__file__).parent/'data/polish_grammar_rules.json'
   if not path.exists():path=Path(__file__).parent/'polish_grammar_rules.json'
   data=json.loads(path.read_text(encoding='utf-8'))
  self.data=data;self.verbs=list(data['valency']);self.prepositions=list(data['prepositions'])
  self.verb_case_matrix=[vector(data['valency'][verb]['object_case'],CASES) for verb in self.verbs]
  self.verb_role_columns=['object_required','recipient_allowed','reflexive_required']
  self.verb_role_matrix=[[int(spec.get('object_required',False)),int(spec.get('recipient',False)),int(spec.get('reflexive',False))] for spec in data['valency'].values()]
  self.preposition_case_matrix=[[int(case in data['prepositions'][prep]) for case in CASES] for prep in self.prepositions]
  self.negation_matrix=[[int(target==('gen' if source=='acc' else source)) for target in CASES] for source in CASES]
  self.role_columns=['actor','object','recipient','modifier','predicate','preposition','connector','negation']
  self.parts=['noun','adjective','verb','pronoun','preposition','conjunction','particle','adverb','numeral','participle']
  allowed={'noun':['actor','object','recipient'],'adjective':['modifier'],'verb':['predicate'],'pronoun':['actor','object','recipient','modifier'],'preposition':['preposition'],'conjunction':['connector'],'particle':['negation'],'adverb':['modifier'],'numeral':['modifier'],'participle':['modifier']}
  self.pos_role_matrix=[[int(role in allowed.get(part,[])) for role in self.role_columns] for part in self.parts]
 def valency(self,lemma,negative=False):
  if lemma not in self.verbs:return None
  i=self.verbs.index(lemma);case_row=list(self.verb_case_matrix[i]);role_row=self.verb_role_matrix[i]
  if negative:case_row=row_product(case_row,self.negation_matrix)
  return dict(object_case=CASES[case_row.index(1)] if 1 in case_row else None,object_required=bool(role_row[0]),recipient=bool(role_row[1]),reflexive=bool(role_row[2]),required_case_vector=case_row,negation_transform=negative)
 def prep_cases(self,prep):
  if prep not in self.prepositions:return []
  return [case for bit,case in zip(self.preposition_case_matrix[self.prepositions.index(prep)],CASES) if bit]
 def case_allows(self,actual,required):return bool(dot(vector(actual,CASES),vector(required,CASES)))
 def agreement(self,left,right,features=('case','number','gender')):
  columns={'case':CASES,'number':NUMBERS,'gender':GENDERS};scores={key:dot(vector(left.get(key),columns[key]),vector(right.get(key),columns[key])) for key in features}
  return dict(compatible=all(scores.values()),scores=scores)
 def subject_agrees(self,subject,verb):
  features=('number','gender') if verb.get('kind')=='praet' else ('number',)
  return self.agreement(subject,verb,features)['compatible']
 def role_allows(self,part,role):return part in self.parts and role in self.role_columns and bool(self.pos_role_matrix[self.parts.index(part)][self.role_columns.index(role)])
 def report(self):return dict(schema='tsi.polish.grammar_matrices/1',case_columns=CASES,verbs=self.verbs,verb_case_matrix=self.verb_case_matrix,verb_role_columns=self.verb_role_columns,verb_role_matrix=self.verb_role_matrix,prepositions=self.prepositions,preposition_case_matrix=self.preposition_case_matrix,negation_matrix=self.negation_matrix,parts=self.parts,role_columns=self.role_columns,pos_role_matrix=self.pos_role_matrix,agreement_columns={'case':CASES,'number':NUMBERS,'gender':GENDERS},operator='integer dot products and row-by-matrix product',scope='Selected grammar; controller required for scope and syntax.')
