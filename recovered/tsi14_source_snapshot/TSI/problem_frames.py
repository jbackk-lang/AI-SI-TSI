"""Typed local problem frames: collect roles before choosing a solver.

Supported relations are explicit; unknown geometry is not inferred from words.
"""
import re
from decimal import Decimal
from request_contract import fold

KEY='numeric_problem_v1'
NUMBER=r'(?<![\w.])-?\d+(?:[.,]\d+)?(?!\w)'
CLOCK=r'(?<!\d)(?:[01]?\d|2[0-3]):[0-5]\d(?!\d)'
ACTIVE='numeric_active_v1'
HISTORY='numeric_history_v1'
BEGIN_WORDS=r'\b(?:zacz\w*|rozpocz\w*|poczat\w*|start\w*|begin\w*)\b'
END_WORDS=r'\b(?:skonczy\w*|konczy\w*|zakonczy\w*|koniec|end\w*|finish\w*)\b'

def requested_time_role(text):
    """Read the requested role from its clause, independently of known data."""
    markers=list(re.finditer(r'\b(?:o ktorej|kiedy|when|what time|podaj|oblicz|wyznacz|calculate|give|find|determine|tell me)\b',text))
    if not markers:return None
    clause=re.split(r'[?;!]|\.(?=\s|$)',text[markers[-1].end():],maxsplit=1)[0]
    begin=bool(re.search(BEGIN_WORDS,clause));end=bool(re.search(END_WORDS,clause))
    return 'ambiguous' if begin and end else 'start' if begin else 'end' if end else None

def clarify(en,pl,english,missing):
    return dict(status='needs_clarification',answer=english if en else pl,missing=[missing])

def replay(app,frame,data,session):
    """All revisions go through the original relation and input checks."""
    roles=frame['roles']
    if frame['topic']=='triangle_angle':
        a,b=roles['known_angles_degrees']
        return _route(app,f'Oblicz kąt trójkąta: {a} i {b} stopni.',data,session)
    target='O której się zacznie?' if roles.get('target')=='start' else 'O której się skończy?'
    return _route(app,f"Spotkanie zaczyna się o {roles['clock']} i trwa {roles['duration_minutes']} minut. {target}",data,session)

def route(app,text,data,session):
    import copy
    if data.get('use_material') or data.get('files') or data.get('paths'):return None
    t=fold(text).strip().rstrip('?.! ');en=data.get('response_language')=='en'
    active=app.store.state(session,ACTIVE) or {}
    navigation=re.fullmatch(r'(?:wroc(?:my)? do|return to|go back to)\s+(?:zadania (?:o |z )?|the )?(trojkat\w*|triangle|czasu|godzin\w*|spotkania|time|meeting)',t)
    revision=None
    if navigation:
        topic='triangle_angle' if navigation[1].startswith(('trojkat','triangle')) else 'elapsed_time'
        history=app.store.state(session,HISTORY) or []
        matches=[r for r in history if r['frame']['topic']==topic]
        if not matches:return clarify(en,'Nie mam w tej rozmowie zapisanego takiego zadania. Podaj dane.','No such task is saved in this conversation. Supply its data.','saved_task')
        active=matches[-1]
        result=replay(app,copy.deepcopy(active['frame']),data,session)
        result['answer']=('Returning to the most recent task of this type.\n' if en else 'Wracam do ostatniego zadania tego typu.\n')+result['answer']
        result['task_continuation']='resume'
    elif re.fullmatch(r'(?:dlaczego(?: tak| taki wynik)?|wyjasnij (?:wynik|obliczenie)|jak to (?:policzyles|obliczyles)|why(?: this result)?|explain (?:the )?(?:result|calculation)|how did you calculate (?:it|that))',t):
        if not active:
            if re.fullmatch(r'(?:dlaczego|why)',t):return None
            return clarify(en,'Które obliczenie mam wyjaśnić?','Which calculation should I explain?','active_calculation')
        frame=active['frame'];result=replay(app,copy.deepcopy(frame),data,session)
        prefix=('The interior angles of a Euclidean triangle sum to 180°. Subtract the two known angles.\n' if en else 'Suma kątów wewnętrznych trójkąta euklidesowego wynosi 180°. Odejmuję dwa znane kąty.\n') if frame['topic']=='triangle_angle' else ('End = start + duration. To find the start, subtract the duration from the end.\n' if en else 'Koniec = początek + czas trwania. Szukając początku, odejmuję czas trwania od końca.\n')
        result['answer']=prefix+result['answer'];result['task_continuation']='explain'
    elif re.match(r'^(?:jednak\b|nie\s*,|poprawka\s*:|correction\s*:|actually\b|zmien\b|change\b|replace\b)',t):
        if not active:
            if app.store.state(session,KEY):return clarify(en,'Najpierw uzupełnij dane bieżącego zadania albo jawnie wróć do poprzedniego. Nie przypiszę tej korekty do starszego wyniku.','Complete the current task data or explicitly return to the previous task. I will not bind this correction to an older result.','current_task_data')
            return None
        frame=copy.deepcopy(active['frame']);roles=frame['roles']
        wrong_unit=(frame['topic']=='elapsed_time' and re.search(r'\b(?:stopni\w*|degrees?|radian\w*|cm|metry|kilometr\w*)\b|°',t)) or (frame['topic']=='triangle_angle' and re.search(r'\b(?:minut\w*|minutes?|godzin\w*|hours?|cm|metry|kilometr\w*)\b',t))
        if wrong_unit:
            return clarify(en,'Jednostka nie pasuje do danych tego zadania. Podaj kąty w stopniach albo czas w minutach, zgodnie z aktywnym zadaniem.','The unit does not match this task. Use degrees for angles or minutes for duration, according to the active task.','matching_unit')
        # Never bind a correction to a different explicitly named subject.
        if frame['topic']=='triangle_angle' and re.search(r'\b(?:spotkani\w*|meeting|minut\w*)\b',t):return None
        if frame['topic']=='elapsed_time' and re.search(r'\b(?:trojkat\w*|triangle|kat\w*|angle\w*)\b',t):return None
        pair=re.search(r'('+NUMBER+r')\s*(?:°|stopni\w*|degrees?|minut\w*|minutes?)?\s*(?:zamiast|instead of)\s*('+NUMBER+r')',t)
        reverse=re.search(r'(?:replace|zmien)\s+('+NUMBER+r')\s*(?:with|na)\s*('+NUMBER+r')',t)
        if (pair or reverse) and len(re.findall(NUMBER,t))!=2:
            return clarify(en,'Widzę więcej niż jedną zmianę lub dodatkowe liczby. Podaj jedną korektę naraz, żebym nie pominął pozostałych danych.','I see multiple changes or additional numbers. Give one correction at a time so that no supplied data is ignored.','single_unambiguous_correction')
        if reverse and not pair:new,old=reverse[2],reverse[1]
        elif pair:new,old=pair[1],pair[2]
        else:new=old=None
        if frame['topic']=='triangle_angle':
            values=roles['known_angles_degrees']
            if old is not None:
                indexes=[i for i,v in enumerate(values) if Decimal(v)==Decimal(old.replace(',','.'))]
            else:
                ordinal=re.search(r'(?:pierwsz\w*|first|drug\w*|second)\s*(?:kat\w*|angle)?\s*(?:na|to|=)?\s*('+NUMBER+r')',t)
                if ordinal:new=ordinal[1];indexes=[0 if re.search(r'pierwsz|first',ordinal[0]) else 1]
                else:indexes=[]
            if len(indexes)!=1:return clarify(en,'Wskaż, który znany kąt zmienić: pierwszy czy drugi, i podaj nową wartość.','Specify the first or second known angle and its new value.','angle_to_replace')
            roles['known_angles_degrees'][indexes[0]]=str(Decimal(new.replace(',','.')))
        else:
            clocks=re.findall(CLOCK,t)
            if len(clocks)==1 and old is None:roles['clock']=clocks[0]
            elif old is not None and Decimal(old.replace(',','.'))==Decimal(roles['duration_minutes']):roles['duration_minutes']=str(Decimal(new.replace(',','.')))
            else:
                duration=re.search(r'(?:czas trwania|duration)\s*(?:na|to|=)?\s*('+NUMBER+r')\s*(?:minut\w*|minutes?)',t)
                if duration:roles['duration_minutes']=str(Decimal(duration[1].replace(',','.')))
                else:return clarify(en,'Wskaż nową godzinę albo czas trwania w minutach.','Specify the new event time or duration in minutes.','time_role_to_replace')
        result=replay(app,frame,data,session)
        revision=dict(previous_frame=active['frame'],previous_answer=active['answer'],operation='replace_input_and_recalculate')
        result['task_continuation']='correct'
        result['revision']=revision
    else:
        result=_route(app,text,data,session)
    if result and result.get('status')=='calculated' and result.get('problem_frame'):
        record=dict(frame=result['problem_frame'],answer=result['answer'],execution_record=result['execution_record'])
        app.store.state(session,ACTIVE,record)
        if result.get('task_continuation') not in ('resume','explain'):
            history=app.store.state(session,HISTORY) or []
            app.store.state(session,HISTORY,(history+[record])[-32:])
    elif result and result.get('status')=='needs_clarification' and result.get('problem_frame') and not result.get('task_continuation'):
        app.store.state(session,ACTIVE,{})
    elif result is None:
        # A topic switch removes active binding; saved tasks require explicit resumption.
        app.store.state(session,ACTIVE,{})
    return result

def _route(app,text,data,session):
    if data.get('use_material') or data.get('files') or data.get('paths'):return None
    t=fold(text);en=data.get('response_language')=='en'
    if re.match(r'^(?:przeczytaj|powtorz|read|repeat|stresc|summarize)\s*:',t):return None
    pending=app.store.state(session,KEY) or {}
    triangle=bool(re.search(r'\b(?:trojkat\w*|triangle)\b',t))
    angles=bool(re.search(r'\b(?:kat\w*|angle\w*)\b',t))
    compute=bool(re.search(r'\b(?:oblicz|policz|wyznacz|znajdz|ile|calculate|compute|find|what|remaining|pozostal\w*|brakujac\w*)\b',t))
    triangle_request=triangle and angles and compute
    continuation=pending.get('topic')=='triangle_angle' and (angles or re.fullmatch(r'[\d\s.,°+]+',t))
    if triangle_request or continuation:
        if re.search(r'\b(?:zewnetrzn\w*|sferycz\w*|spherical|exterior|radian\w*|bok\w*|sides?|wysokosc\w*|height|miedzy|between)\b',t):return None
        values=[Decimal(v.replace(',','.')) for v in re.findall(NUMBER,t)]
        slots=[str(v) for v in values] if len(values)==2 else [None,None]
        if continuation and len(values)==1:
            old=pending.get('roles',{})
            slots=list(old.get('angle_slots') or (old.get('known_angles_degrees',[])+[None,None])[:2])
        if len(values)==1:
            if values[0]<=0 or values[0]>=180:
                return clarify(en,'Kąt wewnętrzny musi być większy od 0° i mniejszy od 180°. Popraw wartość.','An interior angle must be greater than 0° and less than 180°. Correct its value.','consistent_interior_angles')
            ordinal=re.search(r'\b(pierwsz\w*|first|drug\w*|second)\b',t)
            if ordinal:index=0 if ordinal[1].startswith(('pierwsz','first')) else 1
            else:
                empty=[i for i,v in enumerate(slots) if v is None]
                if not empty:return clarify(en,'Który znany kąt chcesz zmienić?','Which known angle should change?','angle_to_replace')
                index=empty[0]
            slots[index]=str(values[0])
            values=[Decimal(v) for v in slots if v is not None]
        frame=dict(topic='triangle_angle',roles={'known_angles_degrees':[str(v) for v in values],'angle_slots':slots},relation='a+b+c=180',domain='Euclidean interior angles')
        if len(values)!=2:
            app.store.state(session,KEY,frame)
            if len(values)==1:
                which=('first' if slots[0] is None else 'second') if en else ('pierwszy' if slots[0] is None else 'drugi')
                message=(f'I have {values[0]}°. Give the {which} known angle in degrees.' if en else f'Znam kąt {values[0]}°. Podaj {which} znany kąt w stopniach.')
            else:message='Give the two known interior angles in degrees.' if en else 'Podaj dwa znane kąty wewnętrzne trójkąta w stopniach.'
            return dict(status='needs_clarification',answer=message,missing=['two_interior_angles_degrees'],problem_frame=frame)
        answer=Decimal(180)-sum(values)
        if any(v<=0 or v>=180 for v in values) or answer<=0:
            return dict(status='needs_clarification',answer='The interior angles must be positive and sum to 180°. Correct the given angles.' if en else 'Kąty wewnętrzne muszą być dodatnie i mieć sumę 180°. Popraw podane kąty.',missing=['consistent_interior_angles'],problem_frame=frame)
        app.store.state(session,KEY,{})
        value=format(answer,'f');a,b=(format(v,'f') for v in values)
        return dict(status='calculated',answer=('The remaining angle: ' if en else 'Pozostały kąt: ')+f'180° − {a}° − {b}° = {value}°.',problem_frame=frame,execution_record=dict(schema='tsi.relation-calculation/1',relation='a+b+c=180',value_degrees=value,verified=sum(values)+answer==180))
    clocks=re.findall(CLOCK,t)
    durations=re.findall(r'(-?\d+(?:[.,]\d+)?)\s*(godzin\w*|godz\.?|hours?|hrs?|minut\w*|min\.?|minutes?)\b',t)
    end=bool(re.search(END_WORDS,t))
    begin=bool(re.search(BEGIN_WORDS,t))
    temporal_request=bool((end or begin) and (clocks or durations))
    temporal_followup=pending.get('topic')=='elapsed_time' and bool(clocks or durations)
    if temporal_request or temporal_followup:
        # A date, recurrence, time-zone conversion or multiple events needs another frame.
        if re.search(r'\b(?:UTC|GMT|stref\w*|timezone|codzien\w*|daily)\b|\d{4}-\d{2}-\d{2}',text,re.I):return None
        if len(clocks)>1:return None
        values=pending.get('roles',{}).copy() if temporal_followup else {}
        requested=requested_time_role(t)
        if requested=='ambiguous':return clarify(en,'Szukamy godziny rozpoczęcia czy zakończenia?','Are we finding the start time or the end time?','time_target')
        target=requested or values.get('target','end')
        # Known end + duration -> start; known start + duration -> end.
        if clocks:values['clock']=clocks[0]
        if durations:values['duration_minutes']=str(sum(Decimal(n.replace(',','.'))*(60 if u.startswith(('godz','hour','hr')) else 1) for n,u in durations))
        values['target']=target
        frame=dict(topic='elapsed_time',roles=values,relation='end=start+duration')
        missing=[k for k in ('clock','duration_minutes') if k not in values]
        if missing:
            app.store.state(session,KEY,frame)
            return dict(status='needs_clarification',answer=('Give '+('the event time.' if 'clock' in missing else 'the duration.')) if en else ('Podaj '+('godzinę zdarzenia.' if 'clock' in missing else 'czas trwania.')),missing=missing,problem_frame=frame)
        duration=Decimal(values['duration_minutes'])
        if duration<0 or duration%1:return dict(status='needs_clarification',answer='Use a non-negative duration in whole minutes.' if en else 'Podaj nieujemny czas trwania w pełnych minutach.',missing=['duration_minutes'],problem_frame=frame)
        hour,minute=map(int,values['clock'].split(':'));initial=hour*60+minute
        total=initial+int(duration)*(-1 if target=='start' else 1);days,minute_of_day=divmod(total,1440)
        value=f'{minute_of_day//60:02}:{minute_of_day%60:02}'
        suffix=(' (day offset: '+str(days)+')' if en else ' (przesunięcie o dni: '+str(days)+')') if days else ''
        app.store.state(session,KEY,{})
        return dict(status='calculated',answer=value+suffix,problem_frame=frame,execution_record=dict(schema='tsi.time-arithmetic/1',relation=frame['relation'],target=target,value=value,day_offset=days,duration_minutes=str(duration),verified=(total-initial==int(duration)*(-1 if target=='start' else 1))))
    # Do not silently retain an old numeric task across unrelated messages.
    if pending:app.store.state(session,KEY,{})
    return None
