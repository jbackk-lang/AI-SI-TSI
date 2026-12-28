"""Exploratory TIMDR language diagnostics over explicit semantic matrices.

The observer supplies frames. This module never infers arbitrary prose from
token frequency, creates an expected answer, or changes model weights.
T/F/U describes checked agreement with supplied evidence, not world truth.
"""
import copy
import hashlib
import json
import re
import unicodedata
from collections import Counter
from sentence_boundaries import split_sentences

VERSION = 'tsi.timdr.language/1'
FIELDS = ('actor', 'action', 'object', 'recipient', 'time', 'location',
          'tense', 'modal', 'condition', 'aspect', 'actor_number',
          'object_number', 'recipient_number', 'temporal_role', 'value')

def fold(value):
    if isinstance(value, bool):return value
    if value is None:return ''
    return ' '.join(unicodedata.normalize('NFC', str(value)).casefold().split())

def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                    allow_nan=False).encode('utf-8')).hexdigest()

def normalized_frame(row):
    return {**{key: fold(row[key]) for key in FIELDS if row.get(key) not in (None, '')},
            'negated': bool(row.get('negated', False))}

def lexical_rhythm(text):
    tokens=re.findall(r'\w+', fold(text), re.UNICODE)
    clauses=[fold(s) for s in split_sentences(text)]
    duplicates=sum(n-1 for n in Counter(clauses).values())
    # Exact repetition is a diagnostic, never evidence of a semantic error.
    return dict(tokens=len(tokens),clauses=len(clauses),repeated_clauses=duplicates,
                repetition_ratio=duplicates/max(1,len(clauses)),
                assessed=['exact_clause_repetition'],unassessed=['general_fluency'])

def tokenize(text):
    return re.findall(r'\w+|[^\w\s]',text,re.UNICODE)

def _sentence_split(text):
    return split_sentences(text)

def style_profile(text):
    """User-proposed structural signals, kept separate from semantic quality.

    Length change is not semantic direction; numbers and punctuation are
    descriptive counts, never automatic errors. The style weights are a fixed
    heuristic from the proposed skeleton, not fitted probabilities.
    """
    tokens=tokenize(text);sentences=_sentence_split(text)
    lengths=[len(tokenize(s)) for s in sentences]
    words=[t for t in tokens if any(c.isalnum() for c in t)]
    stack=[];brackets=[];opening={'(':')','[':']','{':'}'}
    for at,char in enumerate(text):
        if char in opening:stack.append((char,at))
        elif char in ')]}':
            if stack and opening[stack[-1][0]]==char:stack.pop()
            else:brackets.append(dict(kind='unmatched_closing_bracket',offset=at))
    brackets.extend(dict(kind='unclosed_bracket',offset=at) for _,at in stack)
    controls=[dict(kind='control_character',offset=i) for i,c in enumerate(text)
              if unicodedata.category(c)=='Cc' and c not in '\n\r\t']
    repeats=[dict(kind='punctuation_run',offset=m.start()) for m in re.finditer(r'([!?])\1{3,}',text)]
    surface=brackets+controls+repeats
    mean=sum(lengths)/len(lengths) if lengths else 0
    variance=sum((n-mean)**2 for n in lengths)/len(lengths) if lengths else 0
    structural_twist=sum(abs(b-a) for a,b in zip(lengths,lengths[1:]))/((len(lengths)-1)*max(lengths)) if len(lengths)>1 else 0.0
    length_trend=(lengths[-1]-lengths[0])/mean if len(lengths)>1 and mean else 0.0
    rhythm_score=1/(1+variance/(mean*mean)) if mean else 0.0
    anomaly_score=min(1.0,len(surface)/max(1,len(tokens)))
    style_score=(.4*rhythm_score+.2*(1-structural_twist)+.2*(1-min(1,abs(length_trend)))+.2*(1-anomaly_score)) if words else None
    return dict(structural_twist=round(structural_twist,6),length_trend=round(length_trend,6),
        rhythm_score=round(rhythm_score,6),surface_anomaly_score=round(anomaly_score,6),
        style_score=round(max(0,min(1,style_score)),6) if style_score is not None else None,
        sentence_lengths=lengths,mean_sentence_length=round(mean,6),surface_issues=surface,
        number_tokens=sum(t.isdigit() for t in tokens),punctuation_tokens=sum(not any(c.isalnum() for c in t) for t in tokens),
        long_words=sum(len(t)>15 for t in words),
        score_is_probability=False,semantic_quality_assessed=False,weights_calibrated=False)

def twist(text):return style_profile(text)['structural_twist']
def trend(text):return style_profile(text)['length_trend']
def anomalies(text):return style_profile(text)['surface_anomaly_score']
def rhythm(text):return style_profile(text)['rhythm_score']

def fusion_score(text,semantic_state='U'):
    if semantic_state not in ('T','F','U'):raise ValueError('Expected T, F or U')
    if semantic_state=='U' or not text.strip():return None
    if semantic_state=='F':return 0.0
    return style_profile(text)['style_score']

def assess(context, text, observation, previous=None):
    """Compare reader matrices, retaining missing/ambiguous data as unknown.

    context: facts, query, complete. observation: frames, complete, ended.
    A query field '*' is the requested value. Other nonempty fields constrain
    selection; contradictory selected facts disable verification.
    """
    fixed=copy.deepcopy(context)
    facts=[normalized_frame(row) for row in fixed.get('facts',[])]
    query=normalized_frame(fixed.get('query',{}))
    # Missing negation in a query means no polarity constraint, unless asking
    # for the truth of a fully specified proposition.
    if 'negated' not in fixed.get('query',{}):query.pop('negated',None)
    required=set(fixed.get('required_fields',[])) | {k for k,v in query.items() if v=='*'}
    constraints={k:v for k,v in query.items() if v not in ('*','') and k!='negated'}
    selected=[f for f in facts if all(f.get(k,'')==v for k,v in constraints.items())]
    source_conflicts=[]
    for i,a in enumerate(selected):
        for b in selected[i+1:]:
            # Different values for a requested field need an explicit selection
            # policy upstream. A monitor must not silently choose the last fact.
            same_identity=all(a.get(k)==b.get(k) for k in FIELDS if k not in required)
            if same_identity and (any(a.get(k)!=b.get(k) for k in required) or a.get('negated')!=b.get('negated')):
                source_conflicts.append([i,selected.index(b)])
    issues=[];checks=[];precision=[]
    source_ready=bool(fixed.get('complete',False) and selected and not source_conflicts)
    if source_conflicts:issues.append(dict(kind='source_conflict',state='U'))
    elif not source_ready:issues.append(dict(kind='insufficient_evidence',state='U'))
    proposed=[normalized_frame(row) for row in observation.get('frames',[])]
    for i,candidate in enumerate(proposed):
        # Compare only fields actually recovered from the candidate. Missing
        # output roles cannot acquire values from the input matrix.
        visible={k:v for k,v in candidate.items() if v not in ('','*')}
        missing=sorted(k for k in required|set(constraints) if k not in visible)
        matches=[f for f in selected if all(f.get(k)==v for k,v in visible.items())]
        state='T' if source_ready and matches and not missing else 'U'
        errors=[]
        if source_ready and not matches:
            # Choose a nearest fact only for explaining mismatched fields; it
            # cannot make an incomplete reading verified.
            ranked=sorted(selected,key=lambda f:sum(f.get(k)==v for k,v in visible.items()),reverse=True)
            reference=ranked[0]
            differing=[k for k,v in visible.items() if k in reference and reference[k]!=v]
            if differing:
                state='F'
                for name in differing:
                    category=('negation' if name=='negated' else 'time' if name in ('time','temporal_role') or name=='value' and fixed.get('domain')=='time'
                              else 'role' if name in ('actor','recipient','object') else 'unsupported_value')
                    errors.append(dict(kind=category,field=name,state='F',frame_index=i))
        if missing:errors.append(dict(kind='missing_roles',fields=missing,state='U',frame_index=i))
        issues.extend(errors)
        wanted=required|set(constraints)
        covered=sum(k in visible and any(f.get(k)==visible[k] for f in selected) for k in wanted)
        precision.append(covered/max(1,len(wanted)))
        checks.append(dict(index=i,state=state,missing_fields=missing))
    if not observation.get('complete',False):issues.append(dict(kind='reader_unresolved',state='U'))
    if not observation.get('ended',True):issues.append(dict(kind='incomplete_generation',state='U'))
    if not proposed:issues.append(dict(kind='no_semantic_claim',state='U'))
    def edge_signatures(rows,edges):
        signatures=[]
        for edge in edges:
            a,b=edge.get('source_index'),edge.get('target_index')
            if type(a) is not int or type(b) is not int or not (0<=a<len(rows) and 0<=b<len(rows)):
                return None
            left,right=digest(rows[a]),digest(rows[b])
            if edge['kind']=='conjunction':left,right=sorted((left,right))
            signatures.append((edge['kind'],left,right))
        return signatures
    source_edges=edge_signatures(facts,fixed.get('relations',[]))
    output_edges=edge_signatures(proposed,observation.get('relations',[]))
    graph_unresolved=source_edges is None or output_edges is None
    graph_wrong=bool(not graph_unresolved and source_ready and any(edge not in source_edges for edge in output_edges))
    if graph_unresolved:issues.append(dict(kind='reader_unresolved',state='U',field='clause_relations'))
    if graph_wrong:issues.append(dict(kind='clause_relation',state='F'))
    contradiction=any(row['state']=='F' for row in checks) or graph_wrong
    verified=bool(text.strip() and source_ready and proposed and checks and all(row['state']=='T' for row in checks)
                  and observation.get('complete',False) and observation.get('ended',True) and not graph_wrong and not graph_unresolved)
    state='F' if contradiction else 'T' if verified else 'U'
    # Changes between sentences are suspicious only when checked agreement
    # falls. A connective such as "however" is not itself an error.
    transitions=[dict(from_index=i-1,to_index=i,kind='loss_of_supported_meaning')
                 for i in range(1,len(checks)) if checks[i-1]['state']=='T' and checks[i]['state']=='F']
    rhythm=lexical_rhythm(text)
    style=style_profile(text)
    quality=None if state=='U' else 0.0 if state=='F' else style['style_score']
    if quality is not None:quality=round(quality*(1-rhythm['repetition_ratio']),6)
    if previous is not None:
        old=previous.get('precision',{}).get('coverage')
        delta=None if old is None else (sum(precision)/len(precision) if precision else 0)-old
    else:delta=None
    return dict(schema=VERSION,context_sha256=digest(fixed),state=state,verified=verified,
        twist=dict(events=transitions,count=len(transitions)),
        precision=dict(coverage=round(sum(precision)/len(precision),6) if precision else None,
                       within_answer_delta=round(precision[-1]-precision[0],6) if len(precision)>1 else None,
                       revision_delta=round(delta,6) if delta is not None else None),
        anomalies=issues,rhythm=rhythm,structure=style,checks=checks,
        fusion_score=quality,score_is_probability=False,
        scope='agreement with explicit reader matrices; unexplored semantics remain U')

def correction_feedback(report, language='pl'):
    kinds={item['kind'] for item in report['anomalies']}
    if language=='en':
        messages={'role':'Check who performs the action, who receives it and which object is requested.',
                  'negation':'Check the scope and polarity of negation.',
                  'time':'Check the requested temporal role and the order of changes.',
                  'unsupported_value':'Check every stated value against the supplied evidence.',
                  'missing_roles':'Include the roles required by the question.',
                  'reader_unresolved':'Use a complete, unambiguous sentence.',
                  'incomplete_generation':'Finish the answer.'}
        prefix='Review the draft. '
    else:
        messages={'role':'Sprawdź wykonawcę, odbiorcę i obiekt wskazany w pytaniu.',
                  'negation':'Sprawdź zakres i kierunek przeczenia.',
                  'time':'Sprawdź wymaganą rolę czasu i kolejność zmian.',
                  'unsupported_value':'Sprawdź każdą podaną wartość w danych źródłowych.',
                  'missing_roles':'Uwzględnij role wymagane przez pytanie.',
                  'reader_unresolved':'Użyj pełnego, jednoznacznego zdania.',
                  'incomplete_generation':'Dokończ odpowiedź.'}
        prefix='Sprawdź odpowiedź roboczą. '
    return prefix+' '.join(messages[k] for k in sorted(kinds) if k in messages)

class TimdrLanguageRuntime:
    """Bounded neural revision; evidence is immutable, outputs are never filled in."""
    def __init__(self,runtime,observer,weight_guard=None):
        self.runtime=runtime;self.observer=observer;self.guard=weight_guard

    def answer_dynamic(self,prompt,initial,events,slot,at='current',**kwargs):
        from timdr_dynamic_context import build_scene,context_at
        scene=build_scene(initial,events)
        result=self.answer(prompt,context_at(scene,slot,at),**kwargs)
        return {**result,'timdr_dynamic':scene}

    def answer(self,prompt,context,max_revisions=1,language='pl',**kwargs):
        if type(max_revisions) is not int or not 0<=max_revisions<=2:raise ValueError('Revision budget must be 0..2')
        fixed=copy.deepcopy(context);stamp=digest(fixed);attempts=[];current=prompt;constraints=None
        for index in range(max_revisions+1):
            if self.guard:self.guard.verify()
            try:answer=self.runtime.answer(current,**kwargs,**({'output_constraints':constraints} if constraints is not None else {}))
            except ValueError as error:
                if not attempts:raise
                return self._result(attempts,stamp,revision_error=str(error))
            observation=self.observer(answer['text'],fixed)
            observation={**observation,'ended':answer.get('ended_with_eos',True)}
            report=assess(fixed,answer['text'],observation,attempts[-1]['diagnostics'] if attempts else None)
            attempts.append(dict(generation=answer,diagnostics=report))
            if digest(fixed)!=stamp:raise RuntimeError('Context changed during revision')
            if self.guard:self.guard.verify()
            if report['verified'] or any(i['kind'] in ('source_conflict','insufficient_evidence') for i in report['anomalies']):break
            if index and answer['text']==attempts[index-1]['generation']['text']:break
            from timdr_constrained_decoding import build_constraints
            constraints=build_constraints(self.runtime,fixed,self.observer,language)
            if digest(fixed)!=stamp:raise RuntimeError('Context changed while building output constraints')
            current=prompt+'\n'+correction_feedback(report,language)+'\n'+('Answer again.' if language=='en' else 'Odpowiedz ponownie.')
        return self._result(attempts,stamp)

    @staticmethod
    def _result(attempts,stamp,revision_error=None):
        # A fluent but unchecked retry cannot replace the original output.
        selected=next((i for i,row in enumerate(attempts) if row['diagnostics']['verified']),0)
        chosen=attempts[selected]
        return {**chosen['generation'],'timdr_language':chosen['diagnostics'],
                'timdr_revision':dict(attempts=attempts,selected=selected,
                    context_sha256=stamp,reference_replaced_output=False,
                    revision_error=revision_error)}
