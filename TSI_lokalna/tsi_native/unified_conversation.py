"""One conversation path: learned reader -> state -> generator -> TIMDR.

Only user messages can update evidence. Model outputs never become facts.
Time support currently covers one active event in whole hours. Ambiguity is
retained, and the original message is kept even if the reader cannot bind it.
"""
from copy import deepcopy
from timdr_language import TimdrLanguageRuntime,digest
from timdr_language_observers import temporal_observer,temporal_context

def fresh_state():return dict(turns=[],events=[],reader_events=[],uncertain=[],version=0,relational=[],entity_context={})

def update_state(state,text,decision):
    result=deepcopy(state);goal=decision['goal'];bindings=decision.get('bindings',{})
    if goal=='reset' and decision.get('accepted'):return fresh_state()
    if goal in ('state_set','state_change','state_shift'):
        valid=decision.get('accepted',False)
        if goal=='state_set':
            values=bindings.get('SET',[]);valid=valid and len(values)==1 and 0<=values[0]<24
            changes=values if valid else []
        elif goal=='state_change':
            old=bindings.get('OLD',[]);new=bindings.get('NEW',[])
            valid=valid and len(old)==len(new)==1 and all(0<=v<24 for v in old+new)
            if valid and result['events'] and result['events'][-1]['value']!=old[0]:valid=False
            changes=(old if not result['events'] else [])+new if valid else []
        else:
            delta=bindings.get('DELTA',[])
            valid=valid and len(delta)==1 and bool(result['events'])
            changed=result['events'][-1]['value']+delta[0] if valid else None
            valid=valid and 0<=changed<24
            changes=[changed] if valid else []
        if valid:
            for value in changes:result['events'].append(dict(kind='time_event',value=value,source=text,version=result['version']+1))
            result['version']+=1;result['uncertain']=[]
        else:result['uncertain']=['time_event_interpretation']
    elif result['events'] and any(bindings.get(role) for role in ('SET','OLD','NEW','DELTA')) and not (goal=='no_change' and decision.get('accepted')):
        # Uncertainty belongs to a proposed temporal update, not every number
        # mentioned in an unrelated topic. The learned reader supplies the roles.
        result['uncertain']=['unbound_temporal_proposal']
    # no_change never commits a negated operation.
    result['reader_events'].append(dict(text=text,decision=deepcopy(decision)))
    return result

def semantic_context(state,goal):
    if goal not in ('ask_now','ask_before') or state.get('uncertain'):return None
    if len(state['events'])<(2 if goal=='ask_before' else 1):return None
    return temporal_context(dict(facts=state['events'],query=dict(kind='previous_time' if goal=='ask_before' else 'current_time')))

def prompt_for(state,text,goal,tokenizer=None,max_tokens=220,role_tokens=False):
    from adaptive_conversation_context import build_prompt
    return build_prompt(state,text,goal,tokenizer,max_tokens,role_tokens)


class UnifiedConversation:
    def __init__(self,runtime,reader,guard=None,meaning_solver=None):
        self.runtime=runtime;self.reader=reader;self.guard=guard
        self.supervised=TimdrLanguageRuntime(runtime,temporal_observer,guard)
        self.meaning=meaning_solver
    def reply(self,text,state=None,max_new_tokens=160,memory_word=None):
        state=deepcopy(state if state is not None else fresh_state())
        if len(state['turns'])>=128:raise ValueError('Conversation archive limit reached; start a new conversation')
        decision=self.reader.read(text)
        updated=update_state(state,text,decision)
        goal=decision['goal'] if decision.get('accepted') else 'other'
        relational_context=None
        if self.meaning is not None:
            from timdr_language_observers import from_meaning_analysis,meaning_observer
            if not text.strip().endswith('?') and not goal.startswith('ask_'):
                reading=self.meaning.analyze(text,entity_context=updated.get('entity_context'))
                if reading['complete'] and reading['frames']:
                    updated.setdefault('relational',[]).extend(reading['frames'])
                    updated['entity_context']=reading.get('entity_context',{});updated['version']+=1
            if updated.get('relational'):
                source=' '.join(row['source'] for row in updated['relational'])
                reply=self.meaning.answer(source,text)
                if reply and reply.get('query'):
                    relational_context=from_meaning_analysis(reply['matrix'],reply['query'])
        prompt,budget=prompt_for(updated,text,goal,self.runtime.tokenizer,
                               role_tokens=getattr(self.runtime,'conversation_role_tokens',False))
        context=semantic_context(updated,goal)
        if relational_context is not None:
            supervised=TimdrLanguageRuntime(self.runtime,meaning_observer(self.meaning),self.guard)
            result=supervised.answer(prompt,relational_context,max_revisions=1,max_new_tokens=max_new_tokens)
        elif context is not None:
            result=self.supervised.answer(prompt,context,max_revisions=1,max_new_tokens=max_new_tokens)
        else:
            query={}
            if memory_word is not None and updated.get('relational')==state.get('relational') and len(updated.get('relational',[]))==1:
                query['memory_word']=memory_word
            if getattr(self.runtime,'conversation_current_query',False):
                query_state=deepcopy(updated);query_state['turns']=[]
                decoder_text,_=prompt_for(query_state,text,goal,self.runtime.tokenizer)
                query['decoder_text']=decoder_text
            result=self.runtime.answer(prompt,max_new_tokens=max_new_tokens,**query)
        if self.guard:self.guard.verify()
        updated['turns'].append(dict(user=text,assistant=result['text']))
        return dict(answer=result['text'],status='conversation_result',answer_language='pl',
            unified_conversation=dict(reader=decision,context_budget=budget,evidence_version=updated['version'],
                native_generator_used=True,network_lookup=False,semantic_context_available=context is not None or relational_context is not None,
                generation=result,state_sha256=digest(updated))),updated
