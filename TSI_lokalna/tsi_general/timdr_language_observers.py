"""Adapters from existing readers and explicit temporal matrices; no gold labels."""
import re
from timdr_language import fold

def from_meaning_analysis(analysis,query=None):
    from linguistic_entity_context import merge_entity_context
    return dict(facts=analysis.get('frames',[]),query=query or {},
                relations=analysis.get('relations',[]),
                required_fields=[k for k,v in (query or {}).items() if v=='*'],
                complete=bool(analysis.get('complete')),reader='case_and_agreement_matrices',
                entity_context=analysis.get('entity_context',merge_entity_context({},analysis.get('frames',[]))))

def meaning_observer(solver):
    def observe(text,context):
        analysis=solver.analyze(text,entity_context=context.get('entity_context'))
        return dict(frames=analysis['frames'],relations=analysis.get('relations',[]),complete=analysis['complete'])
    return observe

def temporal_context(frame):
    query=frame.get('query',{})
    if query.get('kind') not in ('current_time','previous_time'):raise ValueError('Not a temporal frame')
    events=[row for row in frame.get('facts',[]) if row.get('kind')=='time_event']
    facts=[]
    if events:facts.append(dict(temporal_role='current',value=events[-1]['value']))
    if len(events)>1:facts.append(dict(temporal_role='previous',value=events[-2]['value']))
    return dict(facts=facts,query=dict(temporal_role='previous' if query['kind']=='previous_time' else 'current',value='*'),
                required_fields=['temporal_role','value'],complete=True,domain='time',
                reader='explicit_temporal_event_matrix',input_language_reading_verified=False)

def temporal_observer(text,context):
    """Read a narrow answer grammar, separately from reading the input story.

    A bare value or unspecified time role stays unresolved. This adapter does
    not acquire the role from the query or the value from the source matrix.
    """
    lower=fold(text)
    values=re.findall(r'(?<![\w:])\d{1,2}(?::\d{2})?(?![\w:])',lower)
    previous=bool(re.search(r'\b(?:poprzednia|poprzednią|stara|wcześniejsza|previous|earlier|old)\b',lower))
    current=bool(re.search(r'\b(?:aktualna|obecna|nowa|current|new)\b',lower) or re.search(r'\b(?:spotkanie|zebranie|meeting)\s+(?:jest|będzie|rozpocznie się|zacznie się|zaczyna się|odbędzie się|is|starts)\s+(?:o|at)\b',lower))
    negated=bool(re.search(r'\b(?:nie|not|never|nigdy)\b',lower))
    ambiguous=bool(re.search(r'\b(?:lub|albo|or|perhaps|może)\b',lower))
    if len(values)!=1 or previous==current or ambiguous:
        return dict(frames=[],complete=False)
    return dict(frames=[dict(temporal_role='previous' if previous else 'current',value=values[0],negated=negated)],complete=True)
