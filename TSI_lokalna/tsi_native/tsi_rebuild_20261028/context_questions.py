"""Case questions answered only from the current parsed context, with provenance."""
import hashlib
import json
import re
from pathlib import Path
import torch
from torch import nn
from .inflections import InflectionLexicon

class ContextQuestions(nn.Module):
 def __init__(self):
  super().__init__();self.path=Path(__file__).parent/'data/grammar/questions.json'
  raw=self.path.read_bytes();self.digest=hashlib.sha256(raw).hexdigest();self.rules=json.loads(raw);self.definition=json.dumps(self.rules,sort_keys=True)
  self.words=tuple(self.rules['questions']);self.cases=tuple(self.rules['cases'])
  self.register_buffer('case_match',torch.tensor([[c in self.rules['questions'][w]['cases'] for c in self.cases] for w in self.words],dtype=torch.bool));self.reference=self.case_match.clone()
 def verify(self):
  if hashlib.sha256(self.path.read_bytes()).hexdigest()!=self.digest or json.dumps(self.rules,sort_keys=True)!=self.definition:raise RuntimeError('Question rules changed')
  if not torch.equal(self.case_match,self.reference.to(self.case_match.device)):raise RuntimeError('Question-case matrix changed')
  if self.words!=tuple(self.rules['questions']) or self.cases!=tuple(self.rules['cases']):raise RuntimeError('Question index changed')
  return True
 def prepare(self,context,question,discourse,agreement):
  self.verify();agreement.verify();discourse.verify()
  if not isinstance(question,str) or not question.strip():raise ValueError('Question required')
  tokens=[m.group() for m in re.finditer(r'\w+|[^\w\s]',question)]
  if tokens and tokens[-1]=='?':tokens.pop()
  if len(tokens)>16:return dict(status='needs_grammar_rule',text='',reason='simple_question_scope')
  if not tokens or any(not t.isalpha() for t in tokens):return dict(status='needs_grammar_rule',text='',reason='question_punctuation_not_enabled')
  word=tokens[0].lower()
  if word not in self.words:return dict(status='needs_grammar_rule',text='',reason='question_word_not_enabled',word=word)
  role=self.rules['questions'][word]['role'];other='object' if role=='subject' else 'subject'
  lexicon=agreement.lexicon or InflectionLexicon();analyses=[lexicon.analyse(t) for t in tokens]
  unknown=[t for t,rows in zip(tokens[1:],analyses[1:]) if not rows and t.lower() not in ('nie','się')]
  if unknown:return dict(status='needs_inflection_data',text='',reason='question_unknown_words',words=unknown)
  verbs=[(i,r) for i,rows in enumerate(analyses[1:],1) for r in rows if r['features'].get('pos')=='fin' or (r['features'].get('pos')=='praet' and r['features'].get('agglutination','nagl')=='nagl')]
  positions={i for i,r in verbs}
  if len(positions)!=1:return dict(status='needs_grammar_rule',text='',reason='one_question_predicate_required')
  vi=next(iter(positions));negatives=[i for i,t in enumerate(tokens) if t.lower()=='nie']
  if negatives and negatives!=[vi-1]:return dict(status='needs_clarification',text='',reason='question_negation_scope_required')
  clitics=[i for i,t in enumerate(tokens) if t.lower()=='się']
  reflexive=any(agreement.rules['valency'].get(row['lemma'],{}).get('reflexive') for i,row in verbs if i==vi)
  if len(clitics)!=int(reflexive):return dict(status='needs_clarification',text='',reason='question_reflexive_marker_required' if reflexive else 'question_unexpected_reflexive_marker')
  negative=bool(negatives);remaining=set(range(1,len(tokens)))-{vi}-set(negatives)-set(clitics)
  if len(remaining)>1:return dict(status='needs_grammar_rule',text='',reason='question_modifier_scope_not_enabled')
  condition_index=next(iter(remaining)) if remaining else None
  if condition_index is not None and not any(r['features'].get('pos')=='subst' for r in analyses[condition_index]):return dict(status='needs_grammar_rule',text='',reason='question_condition_noun_required')
  prepared=discourse.prepare(context['clauses'],context['entities'],agreement)
  if prepared['status']!='prepared':return prepared
  bindings={(b['clause'],b['role']):b['referent'] for b in prepared['bindings']}
  def entity(index,field):
   source=context['clauses'][index]['data'].get(field,{})
   identifier=source.get('entity',bindings.get((index,field))) if isinstance(source,dict) else None
   if identifier is None:return None,None,[]
   spec=context['entities'][identifier]
   rows=[r for r in lexicon.analyse(spec['form']) if r['features'].get('pos')=='subst' and r['features'].get('case')=='nom' and r['features'].get('number')==spec['number'] and r['features'].get('gender')==spec['gender']]
   return identifier,spec,rows
  def object_case(reading):
   base=agreement.rules['valency'].get(reading['predicate_lemma'],{}).get('case')
   return agreement.rules['negated_case'].get(base,base) if negative else base
  matches=[];opposites=[];uncertain=[];case_conflicts=[]
  for index,reading in enumerate(context['readings']):
   for _,verb in verbs:
    vf=verb['features'];rf=reading['predicate_features']
    if bool(agreement.rules['valency'].get(verb['lemma'],{}).get('reflexive'))!=reflexive:continue
    if verb['lemma']!=reading['predicate_lemma'] or vf.get('tense')!=rf.get('tense'):continue
    if role=='subject':
     if vf['number']!='sg' or int(vf.get('person',3))!=3:continue
     if vf['pos']=='praet' and vf.get('gender') not in ('m1','m2','m3'):continue
    elif condition_index is not None:
     if vf['number']!=rf['number'] or int(vf.get('person',3))!=int(rf.get('person',3)):continue
    if role not in prepared['clauses'][index]['data']:continue
    case='nom' if role=='subject' else object_case(reading)
    if case not in self.cases or not self.case_match[self.words.index(word),self.cases.index(case)]:case_conflicts.append(index);continue
    if condition_index is not None:
     identifier,spec,rows=entity(index,other)
     other_case='nom' if other=='subject' else object_case(reading)
     signatures={(r['lexeme'],r['features']['number']) for r in rows}
     conditions=[r for r in analyses[condition_index] if r['features'].get('pos')=='subst' and r['features'].get('case')==other_case and (r['lexeme'],r['features'].get('number')) in signatures]
     if not conditions:continue
    identifier,spec,rows=entity(index,role)
    if spec is None:continue
    signature=(entity(index,'subject')[0],entity(index,'object')[0],reading['predicate_lemma'],rf.get('tense'))
    if reading['negative']!=negative:opposites.append(signature);continue
    value=spec['form'] if role=='subject' else prepared['clauses'][index]['data'][role]
    # A grammatical feminine noun is not, by itself, proof of a person.
    if word=='kto':
     full=[]
     for r in rows:full+=lexicon.lookup(r['lemma'],lexeme=r['lexeme'],pos='subst',number=spec['number'],case='nom')
     human=spec['gender']=='m1' or any('imię' in r.get('names',[]) or 'nazwisko' in r.get('names',[]) for r in full)
     if not human:uncertain.append(dict(clause=index,entity=identifier));continue
    matches.append(dict(value=value,clause=index,entity=identifier,signature=signature,role=role))
  if uncertain:return dict(status='needs_clarification',text='',reason='person_meaning_not_confirmed',candidates=uncertain)
  if any(m['signature'] in opposites for m in matches):return dict(status='needs_clarification',text='',reason='contradictory_context_facts')
  if not matches:return dict(status='needs_data',text='',reason='no_matching_context_fact',question_role=role,case_conflicts=sorted(set(case_conflicts)))
  answers=list(dict.fromkeys(m['value'] for m in matches));evidence=[{k:v for k,v in m.items() if k!='signature'} for m in matches]
  return dict(status='prepared',answers=answers,evidence=evidence,question_role=role,negative=negative,question_all_tokens_assigned=True,reference_scope='current_request')
