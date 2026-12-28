"""Request-local references between explicitly supplied clause roles."""
import copy
import torch
from torch import nn
from .inflections import InflectionLexicon
from .agreement import AgreementIssue

class DiscourseIssue(Exception):
 def __init__(self,status,reason,**details):self.result=dict(status=status,text='',reason=reason,**details)

class Discourse(nn.Module):
 GENDERS=('m1','m2','m3','f','n')
 def __init__(self):
  super().__init__();self.register_buffer('gender_match',torch.eye(5,dtype=torch.bool))
 def verify(self):
  if not torch.equal(self.gender_match,torch.eye(5,dtype=torch.bool,device=self.gender_match.device)):raise RuntimeError('Reference agreement matrix changed')
  return True
 def problem(self,status,reason,**details):raise DiscourseIssue(status,reason,**details)
 def prepare(self,clauses,entities,agreement):
  self.verify();agreement.verify()
  if not isinstance(clauses,list) or not clauses:raise ValueError('Nonempty clause list required')
  if not isinstance(entities,dict):raise ValueError('Entity registry required')
  clauses=copy.deepcopy(clauses);entities=copy.deepcopy(entities)
  lexicon=agreement.lexicon or InflectionLexicon();registry={};active=[];bindings=[];forms=[]
  try:
   for key,spec in entities.items():
    if not isinstance(key,str) or not key or not isinstance(spec,dict) or set(spec)-{'form','number','gender'} or not spec.get('form'):raise ValueError('Entity ID and nominative form required')
    surface,number,person,rows=agreement._subject(spec['form'],lexicon,spec.get('number'))
    genders={r['features']['gender'] for r in rows if 'gender' in r.get('features',{})}
    if person!=3:self.problem('needs_instruction','entity_must_be_third_person',entity=key)
    if spec.get('gender') is not None:
     if spec['gender'] not in genders:self.problem('needs_clarification','entity_gender_conflict',entity=key)
     genders={spec['gender']}
    lexemes={r['lexeme'] for r in rows if r['features'].get('gender') in genders}
    registry[key]=dict(form=surface,number=number,genders=genders,lexemes=lexemes)
   for index,clause in enumerate(clauses):
    if not isinstance(clause,dict) or set(clause)-{'data','options','connector'}:raise ValueError('Clause data, options and connector required')
    data=clause.get('data');options=clause.get('options',{})
    if not isinstance(data,dict) or not isinstance(options,dict):raise ValueError('Clause data and options must be mappings')
    if set(options)-{'number','person','negative','tense','mood','gender','aspect','predicate_lexeme','object_case','object_number','object_lexeme'}:raise ValueError('Unknown clause option')
    mentioned=[];reference_subject=False
    for role in ('subject','object'):
     value=data.get(role)
     if not isinstance(value,dict) or not ({'entity','pronoun','referent'} & set(value)):continue
     if 'entity' in value:
      if set(value)!={'entity'}:raise ValueError('Entity mention must contain only its identifier')
      key=value['entity']
      if key not in registry:self.problem('needs_data','unknown_entity',entity=key,clause=index)
      entity=registry[key];data[role]=entity['form'];mentioned.append(key)
      if role=='subject':
       options.setdefault('number',entity['number'])
       if len(entity['genders'])==1:options.setdefault('gender',next(iter(entity['genders'])))
      else:
       options.setdefault('object_number',entity['number'])
       if len(entity['lexemes'])==1:options.setdefault('object_lexeme',next(iter(entity['lexemes'])))
     else:
      if set(value)-{'pronoun','referent'} or not isinstance(value.get('pronoun'),str):raise ValueError('Pronoun form required')
      if role!='subject':self.problem('needs_grammar_rule','object_pronoun_not_enabled',clause=index)
      pronoun=value['pronoun']
      rows=[r for r in lexicon.analyse(pronoun) if r['form'].lower()==pronoun.lower() and r['features'].get('pos')=='ppron3' and r['features'].get('case')=='nom']
      signatures={(r['features']['number'],r['features']['gender']) for r in rows}
      if not signatures:self.problem('needs_inflection_data','unknown_nominative_pronoun',value=pronoun,clause=index)
      candidates=[]
      for key in active:
       entity=registry[key]
       if entity['genders'] and all(any(n==entity['number'] and bool(self.gender_match[self.GENDERS.index(g),self.GENDERS.index(pg)]) for n,pg in signatures) for g in entity['genders']):candidates.append(key)
      selected=value.get('referent')
      if selected is not None:
       if selected not in candidates:self.problem('needs_clarification','reference_not_active_or_incompatible',referent=selected,candidates=candidates,clause=index)
      elif len(candidates)!=1:self.problem('needs_clarification','reference_ambiguous' if candidates else 'reference_missing',candidates=candidates,pronoun=pronoun,clause=index)
      else:selected=candidates[0]
      entity=registry[selected];data[role]=pronoun;reference_subject=True
      options.setdefault('number',entity['number'])
      if len(entity['genders'])==1:options.setdefault('gender',next(iter(entity['genders'])))
      mentioned.append(selected);bindings.append(dict(clause=index,role=role,pronoun=pronoun,referent=selected,candidates=candidates))
    prepared=agreement.prepare(data,**options)
    if prepared['status']!='prepared':return {**prepared,'clause':index}
    connector=clause.get('connector','' if index==0 else '. ')
    if not isinstance(connector,str):raise ValueError('Connector must be text')
    if index==0 and connector:raise ValueError('First clause has no connector')
    if reference_subject and index and not connector.rstrip().endswith(('.', '?','!')):
     subject=prepared['data']['subject'];prepared['data']['subject']=subject[:1].lower()+subject[1:]
    forms.append(dict(data=prepared['data'],connector=connector,agreement=prepared['agreement']))
    for key in mentioned:
     if key not in active:active.append(key)
   return dict(status='prepared',clauses=forms,bindings=bindings,active_entities=active,reference_scope='current_request')
  except (DiscourseIssue,AgreementIssue) as issue:return issue.result
