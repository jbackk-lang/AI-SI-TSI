"""Explicit state-transition matrices for semantic supervision.

Events are supplied by a reader or caller, not guessed from word frequency.
Uncertain/conflicting transitions invalidate the affected slot only. All
snapshots are immutable copies; subsequent events cannot rewrite old answers.
"""
from copy import deepcopy
from decimal import Decimal,InvalidOperation
from timdr_language import digest

def _number(value):
    if isinstance(value,bool):raise ValueError('Boolean is not a numeric operand')
    try:result=Decimal(str(value))
    except InvalidOperation as error:raise ValueError('Invalid numeric operand') from error
    if not result.is_finite():raise ValueError('Numeric operand must be finite')
    return result

def _plain(value):
    return format(value.normalize(),'f') if isinstance(value,Decimal) else value

def build_scene(initial,events):
    if not isinstance(initial,dict) or not 0<len(initial)<=256:raise ValueError('Expected 1..256 initial slots')
    if not isinstance(events,list) or len(events)>64:raise ValueError('Expected at most 64 events')
    current={}
    for name,row in initial.items():
        if not isinstance(name,str) or not isinstance(row,dict) or 'value' not in row:raise ValueError('Invalid state slot')
        current[name]=dict(value=deepcopy(row['value']),unit=row.get('unit',''),known=row.get('known',True))
    snapshots=[deepcopy(current)];trace=[];ids=set()
    for i,event in enumerate(events):
        if not isinstance(event,dict):raise ValueError('Expected an event object')
        event_id=event.get('id',str(i+1));slot=event.get('slot')
        if not isinstance(event_id,str) or event_id in ids or slot not in current:raise ValueError('Invalid event ID or slot')
        ids.add(event_id);before=deepcopy(current[slot]);op=event.get('operation')
        if op not in ('set','add','transfer'):raise ValueError('Unsupported transition operation')
        if event.get('negated') is True:status='negated_no_change'
        elif event.get('certainty','T')!='T':
            current[slot]['known']=False;status='unknown_transition'
        elif event.get('unit',current[slot]['unit'])!=current[slot]['unit']:
            current[slot]['known']=False;status='unit_conflict'
        elif 'expected' in event and (not before['known'] or str(event['expected'])!=str(before['value'])):
            current[slot]['known']=False;status='precondition_conflict'
        elif op=='add' and not before['known']:
            status='unknown_input'
        elif op=='transfer' and ('expected' not in event or 'value' not in event):
            raise ValueError('Transfer needs explicit previous and next holder')
        else:
            if op=='add':current[slot]['value']=_plain(_number(before['value'])+_number(event.get('operand')))
            else:
                if 'value' not in event:raise ValueError('Set/transfer needs a value')
                current[slot]['value']=deepcopy(event['value'])
            current[slot]['known']=True;status='applied'
        trace.append(dict(id=event_id,slot=slot,operation=op,before=before,
                          after=deepcopy(current[slot]),status=status,source=event.get('source')))
        snapshots.append(deepcopy(current))
    return dict(schema='tsi.timdr.dynamic/1',snapshots=snapshots,trace=trace,
                input_sha256=digest(dict(initial=initial,events=events)))

def context_at(scene,slot,at='current'):
    if at not in ('current','previous') and type(at) is not int:raise ValueError('Select current, previous or a snapshot index')
    snapshots=scene['snapshots']
    index=len(snapshots)-1 if at=='current' else len(snapshots)-2 if at=='previous' else at
    if not 0<=index<len(snapshots) or slot not in snapshots[index]:raise ValueError('Requested state is unavailable')
    if at=='previous':
        changes=[i for i in range(1,len(snapshots)) if snapshots[i][slot]!=snapshots[i-1][slot]]
        if not changes:raise ValueError('No previous value for this slot')
        index=changes[-1]-1
    selected=snapshots[index][slot]
    if selected['unit']=='hour':
        role='previous' if at=='previous' else 'current'
        facts=[dict(temporal_role=role,value=selected['value'])] if selected['known'] else []
        return dict(domain='time',facts=facts,query=dict(temporal_role=role,value='*'),
            required_fields=['temporal_role','value'],complete=bool(selected['known']),
            reader='dynamic_state_transition_matrix',snapshot_index=index,
            dynamic_input_sha256=scene['input_sha256'])
    return dict(domain='state',facts=[dict(value=selected['value'])] if selected['known'] else [],
        query=dict(value='*'),required_fields=['value'],complete=bool(selected['known']),
        reader='dynamic_state_transition_matrix',snapshot_index=index,
        dynamic_input_sha256=scene['input_sha256'])
