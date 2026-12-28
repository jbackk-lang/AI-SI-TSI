"""Case/agreement constraint reading of complete simple Polish statements."""
import re
import torch
from torch import nn
from .inflections import InflectionLexicon

class StatementReader(nn.Module):
 def __init__(self):
  super().__init__();self.register_buffer('subject_case',torch.tensor([1,0,0,0,0,0,0],dtype=torch.bool))
 def verify(self):
  expected=torch.tensor([1,0,0,0,0,0,0],dtype=torch.bool,device=self.subject_case.device)
  if not torch.equal(self.subject_case,expected):raise RuntimeError('Subject-case matrix changed')
  return True
 def read(self,text,agreement):
  self.verify();agreement.verify()
  if not isinstance(text,str) or not text.strip():raise ValueError('Nonempty statement required')
  if len(text)>2000:return dict(status='needs_instruction',text='',reason='statement_too_long',characters=len(text))
  tokens=[dict(text=m.group(),start=m.start(),end=m.end()) for m in re.finditer(r'\w+|[^\w\s]',text)]
  if tokens and tokens[-1]['text']=='.':tokens.pop()
  if len(tokens)>16:return dict(status='needs_instruction',text='',reason='simple_statement_scope',tokens=len(tokens))
  punctuation=[t for t in tokens if not t['text'].isalpha()]
  if punctuation:return dict(status='needs_grammar_rule',text='',reason='punctuation_or_symbol_not_enabled',tokens=punctuation)
  lexicon=agreement.lexicon or InflectionLexicon()
  analyses=[lexicon.analyse(t['text']) for t in tokens]
  missing=[t for t,rows in zip(tokens,analyses) if not rows and t['text'].casefold()!='nie']
  if missing:return dict(status='needs_inflection_data',text='',reason='unknown_words',tokens=missing)
  verbs=[]
  for i,rows in enumerate(analyses):
   for row in rows:
    f=row['features']
    if f.get('pos')=='fin' or (f.get('pos')=='praet' and f.get('agglutination','nagl')=='nagl'):
     verbs.append((i,row))
  positions={i for i,row in verbs}
  positions={i for i in positions if all(j==i or tokens[j]['text'].casefold() in ('nie','się') or any(r['features'].get('pos') in ('subst','ppron12','ppron3','adj') for r in rows) for j,rows in enumerate(analyses))}
  if len(positions)!=1:return dict(status='needs_grammar_rule' if len(positions)>1 else 'needs_data',text='',reason='one_finite_predicate_required',positions=sorted(positions))
  verb_index=next(iter(positions));negatives=[i for i,t in enumerate(tokens) if t['text'].casefold()=='nie']
  if negatives and negatives!=[verb_index-1]:return dict(status='needs_clarification',text='',reason='negation_scope_required',tokens=[tokens[i] for i in negatives])
  clitics=[i for i,t in enumerate(tokens) if t['text'].casefold()=='się']
  reflexive=any(agreement.rules['valency'].get(row['lemma'],{}).get('reflexive') for i,row in verbs if i==verb_index)
  if len(clitics)!=int(reflexive):return dict(status='needs_clarification',text='',reason='reflexive_marker_required' if reflexive else 'unexpected_reflexive_marker')
  negative=bool(negatives);remaining=set(range(len(tokens)))-{verb_index}-set(negatives)-set(clitics)
  # Every phrase is backed by a noun/pronoun paradigm. Modifiers must agree
  # with that paradigm; no token or unknown condition may be dropped.
  phrases=[]
  for start in sorted(remaining):
   for end in range(start+1,min(len(tokens),start+3)+1):
    indexes=tuple(range(start,end))
    if not set(indexes)<=remaining:continue
    for head in indexes:
     for noun in analyses[head]:
      f=noun['features']
      if f.get('pos') not in ('subst','ppron12','ppron3'):continue
      if len(indexes)>1 and f['pos']!='subst':continue
      evidence={head:noun};valid=True
      for index in indexes:
       if index==head:continue
       matches=[r for r in analyses[index] if r['features'].get('pos')=='adj' and all(r['features'].get(k)==f.get(k) for k in ('case','number','gender'))]
       if not matches:valid=False;break
       evidence[index]=matches[0]
      if valid:
       surface=' '.join(evidence[i]['form'] for i in indexes)
       phrases.append(dict(indexes=indexes,surface=surface,head=head,noun=noun,evidence=evidence))
  candidates={};unknown_government=set()
  for current_index,verb in verbs:
   if current_index!=verb_index:continue
   vf=verb['features'];lemma=verb['lemma'];number=vf['number'];person=int(vf.get('person',3))
   if bool(agreement.rules['valency'].get(lemma,{}).get('reflexive'))!=reflexive:continue
   for subject in phrases:
    sf=subject['noun']['features'];case=sf.get('case')
    if case not in agreement.cases or not self.subject_case[agreement.cases.index(case)]:continue
    if sf['number']!=number or int(sf.get('person',3))!=person:continue
    if vf['pos']=='praet' and sf.get('gender')!=vf.get('gender'):continue
    leftover=remaining-set(subject['indexes'])
    objects=[None]
    required_case=None
    if leftover:
     if lemma not in agreement.verbs:unknown_government.add(lemma);continue
     row=agreement.government[agreement.verbs.index(lemma)]
     if not row.any():continue
     required_case=agreement.cases[int(row.argmax())]
     if negative:
      required_case=agreement.cases[int(agreement.negation[agreement.cases.index(required_case)].argmax())]
     objects=[obj for obj in phrases if set(obj['indexes'])==leftover and obj['noun']['features'].get('case')==required_case]
    for obj in objects:
     data=dict(subject=subject['surface'],predicate=('nie ' if negative else '')+verb['form']+(' się' if reflexive else ''))
     spans=dict(subject=[tokens[i] for i in subject['indexes']],predicate=[tokens[i] for i in sorted([verb_index]+negatives+clitics)])
     if obj:data['object']=obj['surface'];spans['object']=[tokens[i] for i in obj['indexes']]
     # The key reflects role interpretation, not arbitrary lexical row order.
     key=(subject['indexes'],obj['indexes'] if obj else (),lemma,required_case)
     analysis=dict(data=data,spans=spans,predicate_lemma=lemma,predicate_features=vf,object_case=required_case,
      subject_analysis=subject['noun'],object_analysis=obj['noun'] if obj else None,negative=negative)
     if key not in candidates:candidates[key]=analysis
  values=list(candidates.values())
  if len(values)>1:return dict(status='needs_clarification',text='',reason='multiple_role_interpretations',candidates=values)
  if not values:return dict(status='needs_grammar_rule' if unknown_government else 'needs_clarification',text='',reason='unknown_verb_government' if unknown_government else 'no_complete_role_assignment',predicates=sorted(unknown_government))
  result=values[0];result['data']['subject']=result['data']['subject'][:1].upper()+result['data']['subject'][1:]
  return dict(status='read',**result,tokens=tokens,all_tokens_assigned=True,reading_path='local_dictionary_and_grammar_constraints',native_morphology_engine_used=False)
