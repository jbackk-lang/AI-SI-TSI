"""Source events and directed links -> plan -> native neural decoder.

Unknown scope, competing antecedents and incomplete relevant clauses require
clarification. Long documents are segmented without silently truncating them.
"""
import hashlib,re
from functools import lru_cache
from sentence_boundaries import split_sentences

LINK=re.compile(r'\s*,?\s+\b(i|a|oraz|ale|bo|ponieważ|poniewaz|gdyż|gdyz|więc|wiec|dlatego|potem|następnie)\b\s+',re.I)
CAUSE={'bo','ponieważ','poniewaz','gdyż','gdyz'}
RESULT={'więc','wiec','dlatego'}
PRONOUNS={'on':{'m1','m2','m3'},'ona':{'f'},'ono':{'n'}}

@lru_cache(maxsize=8192)
def analyses(word):
    from native_source_commands_20261101 import lexicon
    return lexicon().analyse(word)

def question_request(question):
    from native_source_commands_20261101 import action_question
    action=action_question(question)
    if action:return dict(**action,kind='action')
    match=re.fullmatch(r'(?is)\s*(dlaczego|czemu)\s+(\w+)(?:\s+(.+?))?[?.! ]*',question)
    if match:return dict(kind='reason',actor=match[2],body=(match[2]+' '+match[3]).strip('?.! ') if match[3] else None)
    match=re.fullmatch(r'(?is)\s*(?:co wynika z tego, że|jaki skutek ma to, że)\s+(.+?)[?.! ]*',question)
    if match:return dict(kind='consequence',body=match[1].strip('?.! '),actor=None)
    match=re.fullmatch(r'(?is)\s*co następuje po tym, że\s+(.+?)[?.! ]*',question)
    if match:return dict(kind='next',body=match[1].strip('?.! '),actor=None)
    return None

def signature(reading):
    tokens=re.findall(r'\w+',reading['text'].casefold())
    rest=[t for i,t in enumerate(tokens) if i!=reading['actor_position'] and i not in reading['predicate_positions'] and t.casefold() not in ('nie','not')]
    return (reading['actor'].casefold(),tuple(reading['predicate_lemmas']),reading['negated'],tuple(sorted(rest)))

def realize(reading,subject=True):
    """Linearize verified roles; preserve case forms and direct negation."""
    if reading.get('language')=='en':return reading['text'].strip().rstrip('.')
    tokens=re.findall(r'\w+',reading['text'])
    predicate=reading['predicate_positions'][0]
    def moved(i,token):
        if i==0 and token[0].isupper():
            rows=analyses(token)
            if rows and all(r['lemma'] and r['lemma'][0].islower() for r in rows):return token[0].lower()+token[1:]
        return token
    objects=[moved(i,t) for i,t in enumerate(tokens) if i!=reading['actor_position'] and i!=predicate and t.casefold()!='nie']
    fields=([reading['actor']] if subject else [])+(['nie'] if reading['negated'] else [])+[moved(predicate,tokens[predicate])]+objects
    return ' '.join(fields)

def explicit_reading(clause):
    from native_source_commands_20261101 import action_clause
    candidates=[]
    for token in dict.fromkeys(re.findall(r'\w+',clause)):
        if any(r['features'].get('pos')=='subst' and r['features'].get('case')=='nom' for r in analyses(token)):
            candidate=action_clause(clause+'.','Co robi '+token+'?')
            if candidate is not None:candidates.append(candidate)
    if len(candidates)==1:return candidates[0]
    if candidates:return None
    from english_source_roles_20261102 import reading as english_reading
    return english_reading(clause)

def parse_clause(clause,entities,previous=None,inherit=False):
    original=clause.strip().rstrip('.')
    if not original or any(c in original for c in ',;:?!'):return None,'unsupported_clause'
    tokens=re.findall(r'\w+',original)
    pronouns=[t for t in tokens if t.casefold() in PRONOUNS]
    reference=None;resolved=original
    if pronouns:
        if len(pronouns)!=1:return None,'ambiguous_pronoun'
        pronoun=pronouns[0]
        matches=[e for e in entities.values() if e['genders']&PRONOUNS[pronoun.casefold()]]
        if len(matches)!=1:return None,'ambiguous_pronoun'
        reference=dict(kind='pronoun',form=pronoun,actor=matches[0]['actor'])
        resolved=re.sub(r'\b'+re.escape(pronoun)+r'\b',matches[0]['actor'],original,count=1)
    reading=explicit_reading(resolved)
    if reading is None and not pronouns and inherit and previous is not None:
        competing=any(any(r['features'].get('pos') in ('subst','ppron3','ppron12') and r['features'].get('case')=='nom'
            and not any(a['features'].get('case')=='acc' and a['lexeme']==r['lexeme'] for a in analyses(t))
            for r in analyses(t)) for t in tokens)
        if not competing:
            reading=explicit_reading(previous['actor']+' '+original)
            if reading:reference=dict(kind='omitted_subject',actor=previous['actor'])
    if reading is None:return None,'unresolved_roles_or_scope'
    reading.update(original=original+'.',reference=reference)
    return reading,None

def document(context):
    if len(context.encode())>65536:return dict(complete=False,issue='document_too_large',clauses=[],groups=[],edges=[],unparsed=[])
    sentences=split_sentences(context)
    if len(sentences)>128:return dict(complete=False,issue='too_many_sentences',clauses=[],groups=[],edges=[],unparsed=[])
    states=[];groups=[];edges=[];unparsed=[];entities={}
    for sentence_index,sentence in enumerate(sentences):
        text=sentence.strip().rstrip('.')
        from english_source_roles_20261102 import reading as english_reading
        # English article 'a' is not the Polish conjunction 'a'.
        parts=[text] if english_reading(text) is not None else LINK.split(text)
        clauses=parts[::2];connectors=[v.casefold() for v in parts[1::2]]
        local=[];local_entities=dict(entities);issue=None
        if len(clauses)>8 or (any(c in CAUSE|RESULT for c in connectors) and len(connectors)>1):issue='ambiguous_link_scope'
        if issue is None:
            for i,clause in enumerate(clauses):
                item,why=parse_clause(clause,local_entities,local[-1] if local else None,
                    inherit=i>0 and connectors[i-1] in ('i','oraz','a','ale'))
                if item is None:issue=why;break
                item['sentence_index']=sentence_index;local.append(item)
                local_entities[item['actor'].casefold()]=dict(actor=item['actor'],genders={f['gender'] for f in item['actor_features'] if 'gender' in f})
        if issue:
            row=dict(source=sentence,reason=issue)
            if issue=='ambiguous_pronoun':
                pronouns=[t for t in re.findall(r'\w+',sentence) if t.casefold() in PRONOUNS]
                if len(pronouns)==1:
                    row.update(pronoun=pronouns[0],candidates=sorted(e['actor'] for e in local_entities.values() if e['genders']&PRONOUNS[pronouns[0].casefold()]))
            unparsed.append(row);continue
        offset=len(states);states.extend(local);entities=local_entities
        groups.append(dict(source=sentence,indices=list(range(offset,offset+len(local))),connectors=connectors))
        for i,connector in enumerate(connectors):
            left,right=offset+i,offset+i+1
            if connector in CAUSE:left,right=right,left
            kind='cause' if connector in CAUSE|RESULT else 'sequence' if connector in ('potem','następnie') else 'contrast' if connector=='ale' else 'conjunction'
            edges.append(dict(kind=kind,from_index=left,to_index=right,connector=connector))
    return dict(complete=not unparsed,clauses=states,groups=groups,edges=edges,unparsed=unparsed)

def plan(context,question):
    from native_source_commands_20261101 import action_clause
    requested=question_request(question)
    if requested is None:return None
    parsed=document(context);states=parsed['clauses'];kind=requested['kind'];actor=requested.get('actor')
    def failure(reason,candidates=None):
        return dict(schema='tsi.source-clause-state/2',status='needs_clarification',reason=reason,
            clauses=states,unparsed=parsed['unparsed'],candidates=candidates or [],source=context,question_kind=kind)
    if parsed.get('issue'):return failure(parsed['issue'])
    ambiguous=next((r for r in parsed['unparsed'] if r['reason']=='ambiguous_pronoun'),None)
    if ambiguous:
        state=failure('ambiguous_pronoun',ambiguous.get('candidates'))
        state['clarification']=dict(source_sentence=ambiguous['source'],pronoun=ambiguous.get('pronoun'),candidates=ambiguous.get('candidates',[]))
        return state
    if not states:return failure(parsed['unparsed'][0]['reason'] if parsed['unparsed'] else 'missing_source')
    if requested.get('body'):
        target=explicit_reading(requested['body'])
        if target is None:return failure('unresolved_question_event')
        selected=[i for i,s in enumerate(states) if signature(s)==signature(target)];actor=target['actor']
    else:selected=[i for i,s in enumerate(states) if s['actor'].casefold()==actor.casefold()]
    if requested.get('predicate_lemmas'):
        selected=[i for i in selected if set(states[i]['predicate_lemmas']) & requested['predicate_lemmas']]
    if not selected:return failure('actor_or_event_not_found')
    if any(re.search(r'(?i)\b'+re.escape(actor)+r'\b',r['source']) or any(re.search(r'(?i)\b'+p+r'\b',r['source']) for p in PRONOUNS)
           or any(any(a['features'].get('pos') in ('fin','praet') for a in analyses(token)) for token in re.findall(r'\w+',r['source']))
           for r in parsed['unparsed']):
        return failure('unparsed_relevant_sentence')
    for i in selected:
        s=states[i];sig=signature(s)
        for other in states:
            other_sig=signature(other)
            if sig[:2]+sig[3:]==other_sig[:2]+other_sig[3:] and s['negated']!=other['negated']:
                return failure('conflicting_polarity',[s['text'],other['text']])
    if kind=='action':
        if any(action_clause(states[i]['text'],question) is None for i in selected):return failure('question_number_mismatch')
        pieces=[];answer_indices=[];answer_edges=[]
        for group in parsed['groups']:
            matching=[i for i in group['indices'] if i in selected]
            if matching:
                answer_indices.extend(matching)
                if len(matching)>1 and matching==group['indices']:
                    value=realize(states[matching[0]])
                    for connector,index in zip(group['connectors'],matching[1:]):
                        omit_subject=connector in ('i','oraz','a','ale') and states[index]['actor'].casefold()==states[matching[0]]['actor'].casefold()
                        value+=(' ' if connector in ('i','oraz') else ', ')+connector+' '+realize(states[index],subject=not omit_subject)
                    pieces.append(value+'.')
                    answer_edges.extend(e for e in parsed['edges'] if e['from_index'] in matching and e['to_index'] in matching)
                else:pieces.extend(realize(states[i])+'.' for i in matching)
    else:
        links=[]
        for edge in parsed['edges']:
            if edge['kind']!=('sequence' if kind=='next' else 'cause'):continue
            anchor='to_index' if kind=='reason' else 'from_index'
            response='from_index' if kind=='reason' else 'to_index'
            if edge[anchor] in selected:links.append(edge)
        if not links:return failure('cause_not_stated' if kind=='reason' else 'sequence_not_stated' if kind=='next' else 'consequence_not_stated')
        pieces=[];answer_indices=[];answer_edges=links
        for edge in links:
            first,second=(edge['to_index'],edge['from_index']) if kind=='reason' else (edge['from_index'],edge['to_index'])
            connector='ponieważ' if kind=='reason' else 'potem' if kind=='next' else 'więc'
            pieces.append(realize(states[first])+', '+connector+' '+realize(states[second])+'.')
            answer_indices.extend((first,second))
    rendered=' '.join(p[0].upper()+p[1:] for p in pieces)
    return dict(schema='tsi.source-clause-state/2',status='planned',selected_text=rendered,
        clauses=states,connectors=[c for g in parsed['groups'] for c in g['connectors']],edges=parsed['edges'],
        selected_indices=selected,subject=actor,question_kind=kind,all_clauses_read=parsed['complete'],
        unparsed=parsed['unparsed'],scope='provided_clauses_and_explicit_links',source=context,
        source_sha256=hashlib.sha256(context.encode()).hexdigest(),
        answer_event_signatures=[signature(states[i]) for i in answer_indices],
        answer_relation_signatures=sorted((e['kind'],signature(states[e['from_index']]),signature(states[e['to_index']])) for e in answer_edges),
        focus_text=states[selected[0]]['text'] if len(selected)==1 else None)

def generate(model,context,question,language='pl'):
    from native_source_commands_20261101 import emit
    state=plan(context,question)
    if state is None:return None
    if state['status']!='planned':
        explanations={
          'ambiguous_pronoun':('Nie wiadomo, kogo oznacza zaimek. Podaj imię tej osoby.','The pronoun is ambiguous. Name the person.'),
          'conflicting_polarity':('W źródle ta sama czynność jest potwierdzona i zaprzeczona. Która wersja obowiązuje?','The source both affirms and denies the same event. Which version is current?'),
          'cause_not_stated':('Źródło nie podaje przyczyny tej czynności.','The source does not state a cause for this event.'),
          'consequence_not_stated':('Źródło nie podaje skutku tej czynności.','The source does not state a consequence for this event.'),
          'sequence_not_stated':('Źródło nie podaje dalszej kolejności zdarzeń.','The source does not state what happens next.'),
        }
        texts=explanations.get(state['reason'],('Nie potwierdziłem odczytu. Wskaż osobę lub doprecyzuj wskazany fragment.','I cannot confirm this reading. Specify the person or clarify the indicated passage.'))
        if state['reason']=='ambiguous_pronoun' and state.get('candidates'):
            options=', '.join(state['candidates'])
            texts=('Zaimek może oznaczać: '+options+'. Wpisz imię właściwej osoby.',
                   'The pronoun could refer to: '+options+'. Enter the correct name.')
        return dict(status='source_needs_clarification',answer=texts[language=='en'],answer_language=language,
            output_verified=False,source_state=state,clarification_reason=state['reason'],
            generator_version='source-state-plan/3',raw_autoregressive_fallback=False)
    output=emit(model,state['selected_text'],language)
    if output.get('status')=='needs_windowing':
        return dict(status='source_needs_clarification',output_verified=False,clarification_reason='output_window_exceeded',
            answer='Narrow the question to one event or person.' if language=='en' else 'Zawęź pytanie do jednej czynności lub osoby.',
            answer_language=language,source_state=state,generator_version='source-state-plan/3')
    from answer_feedback_20261101 import assess
    feedback=assess(model,context,question,output['answer'])
    if feedback['verdict']!='T' or not output['output_verified']:
        return dict(status='source_needs_clarification',answer_language=language,output_verified=False,
            answer='The proposed answer failed the source check.' if language=='en' else 'Proponowana odpowiedź nie przeszła kontroli treści.',
            answer_feedback=feedback,clarification_reason='candidate_feedback_rejected',generator_version='source-state-plan/3')
    output['answer_feedback']=feedback
    output['execution_record'].update(input_document_sha256=state['source_sha256'],
        exact_source_copy=state['selected_text'] in context,
        resolved_references=[s['reference'] for s in state['clauses'] if s.get('reference')])
    output.update(status='source_action_answer' if output['output_verified'] else output['status'],
        generation_method='source_state_plan_then_native_decoder',generator_version='source-state-plan/3',
        source_state=state,evidence=[s['original'] for s in state['clauses']],evidence_scope=state['scope'],
        raw_autoregressive_fallback=False)
    return output
