"""Protected, complete commands over parsed contextual facts."""
import hashlib
import itertools
import json
import re
from pathlib import Path
import torch
from torch import nn
from .inflections import InflectionLexicon
from .entity_kinds import EntityKinds

class ContextCommands(nn.Module):
 def __init__(self):
  super().__init__();self.path=Path(__file__).parent/'data/grammar/commands.json'
  raw=self.path.read_bytes();self.digest=hashlib.sha256(raw).hexdigest();self.rules=json.loads(raw);self.definition=json.dumps(self.rules,sort_keys=True)
  self.verbs=tuple(self.rules['verbs']);self.operations=tuple(self.rules['operations'])
  self.register_buffer('allowed',torch.tensor([[op in self.rules['verbs'][v] for op in self.operations] for v in self.verbs],dtype=torch.bool));self.reference=self.allowed.clone()
 def verify(self):
  if hashlib.sha256(self.path.read_bytes()).hexdigest()!=self.digest or json.dumps(self.rules,sort_keys=True)!=self.definition:raise RuntimeError('Command definitions changed')
  if not torch.equal(self.allowed,self.reference.to(self.allowed.device)) or self.verbs!=tuple(self.rules['verbs']) or self.operations!=tuple(self.rules['operations']):raise RuntimeError('Command matrix changed')
  return True
 def parse(self,command,lexicon):
  if not isinstance(command,str) or not command.strip():raise ValueError('Nonempty command required')
  tokens=re.findall(r'\w+|[^\w\s]',command)
  if tokens and tokens[-1]=='.':tokens.pop()
  if len(tokens)<2:return dict(status='needs_instruction',text='',reason='command_action_and_target_required')
  verb_rows=lexicon.analyse(tokens[0]);noun_rows=lexicon.analyse(tokens[1])
  unknown=[t for t,rows in [(tokens[0],verb_rows),(tokens[1],noun_rows)] if not rows]
  if unknown:return dict(status='needs_inflection_data',text='',reason='command_unknown_words',words=unknown)
  verbs={r['lemma'] for r in verb_rows if r['features'].get('pos')=='impt' and r['features'].get('person')=='2'}
  targets={r['lemma'] for r in noun_rows if r['features'].get('pos')=='subst' and r['features'].get('case')=='acc'}
  choices={self.rules['targets'][n] for v in verbs if v in self.verbs for n in targets if n in self.rules['targets'] and self.allowed[self.verbs.index(v),self.operations.index(self.rules['targets'][n])]}
  if len(choices)!=1:return dict(status='needs_instruction',text='',reason='command_not_enabled_or_ambiguous')
  selectors=[];expect_number=True
  for token in tokens[2:]:
   if expect_number and token.isdecimal():selectors.append(int(token));expect_number=False
   elif not expect_number and token in ('i',','):expect_number=True
   else:return dict(status='needs_grammar_rule',text='',reason='command_extra_condition_not_enabled',token=token)
  if tokens[2:] and expect_number:return dict(status='needs_data',text='',reason='sentence_selector_incomplete')
  return dict(status='parsed',operation=next(iter(choices)),sentence_ids=selectors,all_command_tokens_assigned=True)
 def prepare(self,context,command,discourse,agreement,sentence_ids=None):
  self.verify();agreement.verify();discourse.verify();lexicon=agreement.lexicon or InflectionLexicon()
  parsed=self.parse(command,lexicon)
  if parsed['status']!='parsed':return parsed
  selected=parsed['sentence_ids']
  if sentence_ids is not None:
   if not isinstance(sentence_ids,list) or any(type(i)!=int for i in sentence_ids):raise ValueError('Sentence identifiers must be integer list')
   if selected and selected!=sentence_ids:return dict(status='needs_clarification',text='',reason='conflicting_sentence_selection')
   selected=sentence_ids
  count=len(context['clauses']);op=parsed['operation']
  if len(set(selected))!=len(selected) or any(i<1 or i>count for i in selected):return dict(status='needs_clarification',text='',reason='invalid_sentence_selection',available=list(range(1,count+1)))
  if op=='compare':
   if not selected and count==2:selected=[1,2]
   if len(selected)!=2:return dict(status='needs_data',text='',reason='select_two_sentences',available=list(range(1,count+1)))
  elif not selected:selected=list(range(1,count+1))
  prepared=discourse.prepare(context['clauses'],context['entities'],agreement)
  if prepared['status']!='prepared':return prepared
  bindings={(b['clause'],b['role']):b['referent'] for b in prepared['bindings']}
  facts=[];used=[]
  for identifier in selected:
   index=identifier-1;clause=context['clauses'][index];reading=context['readings'][index];entities={}
   data=dict(prepared['clauses'][index]['data'])
   for role in ('subject','object'):
    raw=clause['data'].get(role,{})
    entity=raw.get('entity',bindings.get((index,role))) if isinstance(raw,dict) else None
    entities[role]=entity
    if entity is not None and entity not in used:used.append(entity)
    if role=='subject' and entity is not None:data[role]=context['entities'][entity]['form']
   vf=reading['predicate_features']
   facts.append(dict(sentence=identifier,subject=entities['subject'],object=entities['object'],predicate=reading['predicate_lemma'],tense=vf['tense'],negative=reading['negative'],surface=' '.join(data.values())+'.'))
  evidence=[];details={};answers=[]
  if op=='list_people':
   kinds=EntityKinds(lexicon,self.rules);uncertain=[]
   for entity in used:
    result=kinds.classify(context['entities'][entity]);evidence.append(dict(entity=entity,**result))
    if result['kind']=='person':answers.append(context['entities'][entity]['form'])
    elif result['kind']=='unknown':uncertain.append(entity)
   if uncertain:return dict(status='needs_clarification',text='',reason='entity_person_kind_unknown',entities=[dict(id=e,form=context['entities'][e]['form']) for e in uncertain],evidence=evidence,confirmed_people=answers)
   text=', '.join(dict.fromkeys(answers))+'.' if answers else 'Nie znaleziono osób w wybranych zdaniach.'
  elif op=='list_actions':
   seen=set()
   for fact in facts:
    signature=tuple(fact[k] for k in ('subject','object','predicate','tense','negative'))
    if signature not in seen:answers.append(fact['surface']);seen.add(signature)
   text='\n'.join(answers);evidence=facts
  elif op=='compare':
   left,right=facts;fields=('subject','predicate','object','tense','negative')
   labels=dict(subject='podmiot',predicate='czynność',object='dopełnienie',tense='czas',negative='zaprzeczenie')
   differences=[dict(field=f,left=left[f],right=right[f]) for f in fields if left[f]!=right[f]]
   details=dict(left=left,right=right,differences=differences,equivalent=not differences)
   text=(f"Zdania {left['sentence']} i {right['sentence']} wyrażają ten sam odczytany fakt." if not differences else f"Zdanie {left['sentence']}: {left['surface']}\nZdanie {right['sentence']}: {right['surface']}\nRóżnice: "+', '.join(labels[d['field']] for d in differences)+'.')
   evidence=facts
  else:
   contradictions=[]
   for left,right in itertools.combinations(facts,2):
    if all(left[k]==right[k] for k in ('subject','object','predicate','tense')) and left['negative']!=right['negative']:contradictions.append(dict(left=left,right=right))
   details=dict(contradictions=contradictions)
   text='\n'.join(f"Zdania {pair['left']['sentence']} i {pair['right']['sentence']}: {pair['left']['surface']} / {pair['right']['surface']}" for pair in contradictions) if contradictions else 'Brak sprzeczności w odczytanych faktach.'
   evidence=contradictions
  return dict(status='prepared',operation=op,output=text,evidence=evidence,details=details,sentence_ids=selected,all_command_tokens_assigned=True,reference_scope='current_request')
