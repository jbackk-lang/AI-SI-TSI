"""Experimental evidence-state planner, separate from free text generation.

Learned reading proposes values. Explicit source checks accept or reject them.
The report renderer is deterministic and is never scored as neural conversation.
"""
import re,hashlib
from context_span_reader_20261101 import read_source

FIELD=re.compile(r'(?:^|[.;]\s+|\n)\s*([^\W\d_][^:.\n]*):\s*')

def facts(context):
 matches=list(FIELD.finditer(context));result=[]
 for i,match in enumerate(matches):
  end=matches[i+1].start() if i+1<len(matches) else len(context)
  value=context[match.end():end].rstrip(' .;\n\r\t')
  if not value:continue
  start=len(context[:match.end()].encode())
  result.append(dict(id=i,label=match[1].strip(),value=value,
    byte_start=start,byte_end=start+len(value.encode()),
    source_sha256=hashlib.sha256(context.encode()).hexdigest()))
 return result

def label_terms(model,text):
 terms=set()
 for word in re.findall(r'[^\W\d_]+',text.casefold()):
  lemmas,known,content=model.lexical_features.info(word)
  terms.add(word);terms.update(lemmas)
 return terms

def inspect_source(model,question,context):
 records=facts(context);groups={}
 for record in records:groups.setdefault(record['label'].casefold(),[]).append(record)
 conflicts=[dict(label=items[0]['label'],values=sorted({x['value'] for x in items}))
   for items in groups.values() if len({x['value'] for x in items})>1]
 qterms=label_terms(model,question)
 labels=[(items[0]['label'],label_terms(model,items[0]['label'])) for items in groups.values()]
 requested=[]
 for label,terms in labels:
  others=set().union(*(t for name,t in labels if name!=label))
  distinctive=terms-others
  if qterms&(distinctive or terms):requested.append(label)
 all_fields=bool(re.search(r'\b(?:obie|oba|wszystkie|both|all)\b',question.casefold()))
 if all_fields:requested=[x[0] for x in labels]
 return dict(records=records,conflicts=conflicts,requested=requested,all_fields=all_fields)

def candidate(model,question,context,records,requested=None):
 read=read_source(model,question,context)
 out=dict(question=question,reader=read,accepted=False)
 if read.get('status')=='not_found':return dict(out,status='not_found',reason='learned_reader_found_no_answer')
 if read.get('status')!='read':return dict(out,status='unresolved',reason='reader_did_not_complete')
 if requested is None:return dict(out,status='unresolved',reason='question_role_not_resolved; do not guess from a returned number')
 # A value is accepted only if both learned boundaries cover a whole field.
 selected=[f for f in records if read['start']==f['byte_start']+6
   and read['end']==f['byte_end']+5 and read['text']==f['value']]
 if len(selected)!=1:return dict(out,status='unresolved',reason='selected_span_is_not_one_complete_value')
 fact=selected[0]
 if requested is not None and fact['label'].casefold()!=requested.casefold():
  return dict(out,status='unresolved',reason='selected_value_belongs_to_another_role',proposed_fact=fact)
 return dict(out,status='supported',accepted=True,fact=fact)

def plan(model,question,context,stability=True):
 field=inspect_source(model,question,context)
 state=dict(schema='tsi.evidence_state/1',question=question,input_kind='labeled_facts',
   operation='retrieve_labeled_values',interpretation_scope='field retrieval, not general inference or physical trajectory prediction',
   field=field['records'],conflicts=field['conflicts'],hypotheses=[],selected=[],
   status='unresolved',stability_checked=False,free_language_generated=False,
   stability_kind='invariance_under_reordering_and_formatting, not physical dynamic stability',
   rules_used=['whole_value_boundaries','source_membership','role_consistency','duplicate_role_conflicts'])
 if not field['records']:return dict(state,reason='no_labeled_facts; other_input_types_require_an_adapter')
 if field['conflicts']:return dict(state,status='conflicting_data',reason='same_role_has_different_values_without_resolution')
 requested=field['requested']
 queries=[('Podaj '+label+'?',label) for label in requested] if len(requested)>1 else [(question,requested[0] if requested else None)]
 for query,label in queries:
  first=candidate(model,query,context,field['records'],label);state['hypotheses'].append(first)
  if stability:
   reordered=' '.join(f['label']+': '+f['value']+'.' for f in reversed(field['records']))
   second_field=facts(reordered)
   second=candidate(model,query,reordered,second_field,label)
   same=(first['status']==second['status'] and
     (first['status']!='supported' or (first['fact']['label'],first['fact']['value'])==(second['fact']['label'],second['fact']['value'])))
   first['order_check']=dict(stable=same,transform='reverse_and_standardize_field_format',reader_status=second['status'],reader=second['reader'])
   if not same:return dict(state,status='unstable',reason='answer_changes_when_facts_are_reordered',stability_checked=True)
  if first['accepted']:state['selected'].append(first['fact'])
 state['stability_checked']=stability
 if all(h['accepted'] for h in state['hypotheses']):state['status']='supported'
 elif all(h['status']=='not_found' for h in state['hypotheses']):state['status']='not_found'
 elif state['selected']:state['status']='partial'
 return state

def render_report(state):
 if state['status']=='supported':text='\n'.join(f['label']+': '+f['value'] for f in state['selected'])
 elif state['status']=='conflicting_data':text='Dane do uzgodnienia: '+ '; '.join(x['label']+' — '+', '.join(x['values']) for x in state['conflicts'])
 elif state['status']=='not_found':text='Odczyt nie znalazł odpowiedzi w podanych danych.'
 else:text='Wymaga wyjaśnienia: '+state.get('reason','niepotwierdzony odczyt')
 return dict(text=text,method='deterministic_report_of_validated_state',neural_conversation=False)
