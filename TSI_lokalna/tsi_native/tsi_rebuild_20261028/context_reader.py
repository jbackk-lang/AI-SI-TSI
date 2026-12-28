"""Bridge from complete statement readings to the request-local discourse model."""
import re
from .inflections import InflectionLexicon

class ContextReader:
 def prepare(self,text,statement_reader,agreement):
  if not isinstance(text,str) or not text.strip():raise ValueError('Nonempty context required')
  if len(text)>4000:return dict(status='needs_instruction',text='',reason='context_too_long')
  if any(c in text for c in '!?'):return dict(status='needs_grammar_rule',text='',reason='declarative_context_required')
  parts=list(re.finditer(r'[^.]+(?:\.|$)',text));clauses=[];entities={};identities={};readings=[]
  cursor=0
  for part in parts:
   if text[cursor:part.start()].strip():return dict(status='needs_grammar_rule',text='',reason='context_separator_not_enabled')
   cursor=part.end()
  if text[cursor:].strip():return dict(status='needs_grammar_rule',text='',reason='context_separator_not_enabled')
  lexicon=agreement.lexicon or InflectionLexicon()
  for clause_index,part in enumerate(parts):
   sentence=part.group().strip()
   if not sentence:continue
   reading=statement_reader.read(sentence,agreement)
   if reading['status']!='read':return {**reading,'clause':clause_index}
   readings.append(reading);data={};vf=reading['predicate_features']
   options=dict(negative=reading['negative'],tense=vf['tense'],aspect=vf['aspect'])
   data['predicate']=reading['predicate_lemma']
   for role in ('subject','object'):
    row=reading.get(role+'_analysis')
    if row is None:continue
    if len(reading['spans'][role])!=1:return dict(status='needs_grammar_rule',text='',reason='context_modified_phrase_not_enabled',clause=clause_index,field=role)
    f=row['features']
    if f['pos'] in ('ppron12','ppron3'):
     if f['pos']!='ppron3' or role!='subject':return dict(status='needs_grammar_rule',text='',reason='context_pronoun_role_not_enabled',clause=clause_index,field=role)
     data[role]=dict(pronoun=reading['data'][role].lower());continue
    source=reading['spans'][role][0]['text']
    alternatives=[r for r in lexicon.analyse(source) if all(r['features'].get(k)==f.get(k) for k in ('pos','case','number'))]
    signatures={(r['lexeme'],r['features']['gender']) for r in alternatives}
    if len(signatures)!=1:return dict(status='needs_clarification',text='',reason='context_entity_lexeme_ambiguous',clause=clause_index,field=role,candidates=sorted(signatures))
    lexeme,gender=next(iter(signatures));key=(lexeme,f['number'])
    if key not in identities:
     rows=lexicon.lookup(row['lemma'],lexeme=lexeme,pos='subst',case='nom',number=f['number'],gender=gender)
     forms={r['form'] for r in rows}
     if len(forms)!=1:return dict(status='needs_inflection_data',text='',reason='entity_nominative_ambiguous',clause=clause_index,field=role,candidates=sorted(forms))
     identifier='e'+str(len(entities));identities[key]=identifier
     entities[identifier]=dict(form=next(iter(forms)),number=f['number'],gender=gender)
    data[role]=dict(entity=identities[key])
   clauses.append(dict(data=data,options=options))
  if not clauses:return dict(status='needs_data',text='',reason='context_statements_missing')
  return dict(status='prepared',clauses=clauses,entities=entities,readings=readings,roles_supplied_by_user=False)
