"""Compose dimensional reading, an existing relation solver and equation audit."""
import copy,re
from datetime import date,datetime,time,timedelta
from fractions import Fraction
from request_contract import fold
KEY='compound_motion_v1'
NUM=r'(?<![\w.])-?\d{1,12}(?:[.,]\d{1,9}|/\d{1,12})?'
TARGETS={'distance':r'\b(?:drog\w*|dystans\w*|odleglosc\w*|distance)\b',
         'speed':r'\b(?:predkosc\w*|speed|how fast)\b',
         'time':r'\b(?:czas\w*|jak dlugo|how long|time)\b'}
LABELS={'distance':('droga','distance'),'speed':('prędkość','speed'),'time':('czas','time')}

TARGETS.update({
    'mass': r'\b(?:mas[aye]|mase|wazy|mass|weigh)\b',
    'density': r'\b(?:gestosc\w*|density)\b',
    'volume': r'\b(?:objetosc\w*|pojemnosc\w*|volume|capacity)\b',
    'flow': r'\b(?:przeplyw\w*|wydajnosc\w*|flow)\b',
})
LABELS.update(mass=('masa','mass'),density=('gęstość','density'),
              volume=('objętość','volume'),flow=('przepływ','flow rate'))
MODELS={
    'motion': ('distance','speed','time'),
    'density': ('mass','density','volume'),
    'flow': ('volume','flow','time'),
}
KINDS={'distance':'length', **{role:role for roles in MODELS.values() for role in roles if role!='distance'}}
DEFAULT_UNITS=dict(speed='km/h',time='min',mass='kg',density='kg/m³',volume='l',flow='l/min')
MODEL_NAMES={'motion':('ruch jednostajny','uniform motion'),
             'density':('masa, gęstość i objętość','mass, density and volume'),
             'flow':('napełnianie ze stałym przepływem','filling at a constant flow rate')}


def clarification(en,pl,english,role):
    return dict(status='needs_clarification',answer=english if en else pl,missing=[role])

def read_quantities(text, model):
    from math_request_tools import resolve_unit
    from physical_units import KINDS as unit_kinds,UnitError
    dimensions={unit_kinds[KINDS[role]]:role for role in MODELS[model]}
    matches=list(re.finditer(NUM,text));found={};issues=[]
    for i,match in enumerate(matches):
        end=matches[i+1].start() if i+1<len(matches) else len(text)
        tail=text[match.end():end].lstrip();pieces=list(re.finditer(r'\S+',tail))[:4];candidates=[]
        for piece in pieces:
            literal=tail[:piece.end()].rstrip('.,?!;')
            if not literal or len(literal)>80:continue
            try:unit,normalized=resolve_unit(literal)
            except UnitError:continue
            if unit.dimensions in dimensions and not unit.offset:candidates.append((piece.end(),dimensions[unit.dimensions],normalized))
        if not candidates:issues.append(dict(number=match[0],reason='quantity_unit_not_identified'));continue
        _,role,unit=max(candidates)
        if role in found:issues.append(dict(role=role,reason='multiple_values_for_role'));continue
        found[role]=dict(value=match[0].replace(',','.'),unit=unit)
    return found,issues

def execute(app,frame,en):
    if frame['model']=='staged_flow':
        return execute_staged_flow(frame,en)
    if frame['model']=='staged_motion':
        return execute_staged_motion(frame,en)
    from relations import solve_relation
    from physical_units import parse_unit
    from reasoning_audit import audit
    model=frame['model']
    r=solve_relation(dict(model=model,target=frame['target'],givens=frame['givens'],output_unit=frame['output_unit']))
    if r['status']!='solved':
        missing=[role for role in MODELS[model] if role!=frame['target'] and role not in frame['givens']]
        names=', '.join(LABELS[role][en] for role in missing)
        if names:
            answer=('Missing: ' if en else 'Brakuje: ')+names+'.'
        else:
            answer='Check that the quantities are consistent and in the allowed range.' if en else 'Sprawdź zgodność danych i dopuszczalny zakres wartości.'
        return dict(status='needs_clarification',answer=answer,missing=missing,compound_frame=frame,relation_result=r)
    solution=r['solutions'][0];value=solution['exact'];target=frame['target'];factor=str(parse_unit(frame['output_unit']).factor)
    terms={row['field']:'('+row['canonical']+')' for row in r['conversions']}
    terms[target]=f'({factor})*x'
    product,left,right=MODELS[model]
    equation=f'{terms[product]}={terms[left]}*{terms[right]}'
    checked=audit(dict(mode='steps',domain='nonnegative',steps=equation+'\nx='+value))
    if checked['status']!='confirmed':return clarification(en,'Nie potwierdzono spójności obliczenia. Sprawdź dane.','The calculation consistency check did not pass. Check the data.','verified_calculation')
    names=[LABELS[role][en] for role in MODELS[model]]
    lines=['Model: '+MODEL_NAMES[model][en]+', '+names[0]+' = '+names[1]+' × '+names[2]+'.']
    for row in r['conversions']:lines.append(f"{row['input']} {row['unit']} = {row['canonical']} {row['canonical_unit']}")
    lines.extend([('Equation (x in ' if en else 'Równanie (x w ')+frame['output_unit']+'): '+equation,
                  ('Result: ' if en else 'Wynik: ')+value+' '+frame['output_unit'],
                  'Equation and domain checks passed.' if en else 'Kontrola równania i dziedziny przeszła.'])
    return dict(status='compound_math_result',answer='\n'.join(lines),compound_frame=frame,relation_result=r,audit_result=checked,
                execution_record=dict(schema=('tsi.compound-motion/1' if model=='motion' else 'tsi.compound-'+model+'/1'),target=target,exact=value,unit=frame['output_unit'],equation=equation,verified=True),
                tool_chain=['quantity_roles','unit_conversion','relation_solver','equation_audit','explanation'])

FIRST_STAGE=r'\b(?:najpierw|pocz[aą]tkowo pompa|pierwszy etap|first(?: stage)?)\b'
SECOND_STAGE=r'\b(?:nast[eę]pnie|potem|p[oó][źz]niej|drugi etap|then|second stage)\b'


def canonical(quantity):
    from physical_units import parse_unit
    return Fraction(quantity['value'])*Fraction(str(parse_unit(quantity['unit']).factor))


def execute_staged_flow(frame,en):
    from physical_units import parse_unit

    factor=Fraction(str(parse_unit(frame['output_unit']).factor))
    try:
        initial=canonical(frame['initial'])/factor
        pairs=[(canonical(stage['flow']),canonical(stage['time'])) for stage in frame['stages']]
    except (ValueError,ZeroDivisionError):
        return clarification(en,'Sprawdź zapis liczby w danych.','Check the numeric values.','valid_flow_values')
    if initial<0 or any(min(pair)<0 for pair in pairs):
        return clarification(en,'Podaj nieujemną objętość, czas i przepływ.','Use nonnegative volume, duration and flow.','nonnegative_flow_data')
    increments=[flow*time/factor for flow,time in pairs]
    unit=frame['output_unit']
    total=initial+sum(increments)
    lines=[('Initial volume: ' if en else 'Objętość początkowa: ')+f'{initial} {unit}']
    for index,(stage,volume) in enumerate(zip(frame['stages'],increments),1):
        flow,time=stage['flow'],stage['time']
        lines.append(f"{'Stage' if en else 'Etap'} {index}: {flow['value']} {flow['unit']} × {time['value']} {time['unit']} → {volume} {unit}")
    lines.append(('Final volume: ' if en else 'Objętość końcowa: ')+f'{initial} + {increments[0]} + {increments[1]} = {total} {unit}')
    return dict(status='compound_math_result',answer='\n'.join(lines),compound_frame=frame,
                execution_record=dict(schema='tsi.compound-staged-flow/1',target='volume',exact=str(total),unit=unit),
                tool_chain=['quantity_roles','unit_conversion','exact_arithmetic','explanation'])


def read_staged_flow(text,en):
    from math_request_tools import resolve_unit
    from physical_units import KINDS as unit_kinds,UnitError

    first=re.search(FIRST_STAGE,text,re.I)
    second=re.search(SECOND_STAGE,text[first.end():],re.I) if first else None
    if not second or re.search(SECOND_STAGE,text[first.end()+second.end():],re.I):
        return clarification(en,'Rozdziel dwa etapy słowami „najpierw” i „potem”.','Separate the two stages with “first” and “then”.','two_flow_stages')
    opening=text[:first.start()]
    givens,issues=read_quantities(opening,'flow')
    if issues or set(givens)-{'volume'} or re.search(r'\b(?:pojemnosc|miesci|capacity)\b',fold(opening)):
        return clarification(en,'Podaj, ile cieczy jest w zbiorniku na początku.','State the initial amount of liquid in the tank.','initial_volume')
    initial=givens.get('volume')
    if initial is None:
        if not re.search(r'\b(?:pust\w*|empty)\b',fold(opening)):
            return clarification(en,'Ile cieczy jest w zbiorniku na początku?','How much liquid is in the tank initially?','initial_volume')
        initial=dict(value='0',unit='l')
    boundary=first.end()+second.start()
    raw_end=text[first.end()+second.end():]
    request=re.search(r'\b(?:ile|oblicz|policz|wyznacz|how much|calculate|find)\b',raw_end,re.I)
    question=raw_end[request.start():] if request else ''
    if not question or not re.search(r'\b(?:objetosc\w*|litr\w*|wod\w*|ciecz\w*|volume|liquid|water|litres?|liters?)\b',fold(question)) or re.search(TARGETS['time'],fold(question)):
        return clarification(en,'Czy mam obliczyć końcową objętość cieczy po obu etapach?','Should I calculate the final volume after both stages?','final_volume_target')
    stages=[]
    for index,part in enumerate((text[first.end():boundary],raw_end[:request.start()]),1):
        stage,issues=read_quantities(part,'flow')
        if issues or set(stage)!={'flow','time'} or re.search(r'\b(?:nie|not|wyciek\w*|odplyw\w*|zmienn\w*|leak\w*|drain\w*|variable)\b',fold(part)):
            return clarification(en,f'Podaj jeden stały przepływ i czas dla etapu {index}.',f'Provide one constant flow rate and duration for stage {index}.',f'stage_{index}_flow_and_time')
        stages.append(stage)
    unit='l'
    unit_question=re.sub(r'\b(?:w\s+zbiorniku|in\s+the\s+tank)\b','',question,flags=re.I)
    explicit=re.search(r'\b(?:w|in)\s+([^?!.]+)$',unit_question.rstrip(' ?!.'),re.I)
    if explicit:
        try:resolved,unit=resolve_unit(explicit[1])
        except UnitError:
            return clarification(en,'Podaj jednostkę końcowej objętości.','Specify the final volume unit.','result_unit')
        if resolved.dimensions!=unit_kinds['volume']:
            return clarification(en,'Jednostka wyniku musi mierzyć objętość.','The result unit must measure volume.','result_unit')
    return execute_staged_flow(dict(model='staged_flow',target='volume',initial=initial,stages=stages,output_unit=unit),en)


def read_staged_motion(text,en):
    boundary=re.search(SECOND_STAGE,text,re.I)
    tail=text[boundary.end():]
    question=re.search(r'\b(?:ile|jak\w*|oblicz|policz|wyznacz|what|how|calculate|find)\b',tail,re.I)
    if not question or re.search(SECOND_STAGE,tail,re.I):
        return clarification(en,'Podaj dwa odcinki i zapytaj o łączną drogę lub średnią prędkość.','Give two legs and ask for total distance or average speed.','two_motion_stages')
    query=fold(tail[question.start():])
    average_requested=bool(re.search(r'\b(?:sredni\w*|average)\b',query))
    distance_requested=bool(re.search(r'\b(?:drog\w*|dystans\w*|odleglosc\w*|distance|how far)\b',query))
    if not (average_requested or distance_requested):
        return clarification(en,'Czy szukasz łącznej drogi lub średniej prędkości?','Are you looking for total distance or average speed?','staged_motion_target')
    stages=[]
    for index,part in enumerate((text[:boundary.start()],tail[:question.start()]),1):
        stage,issues=read_quantities(part,'motion')
        if issues or set(stage)!={'speed','time'} or re.search(r'\b(?:nie|not|postoj\w*|przerw\w*|zmienn\w*|przyspiesz\w*|hamuj\w*|stop\w*|break\w*|variable|accelerat\w*)\b',fold(part)):
            return clarification(en,f'Podaj jedną stałą prędkość i czas dla odcinka {index}.',f'Give one constant speed and duration for leg {index}.',f'leg_{index}_speed_and_time')
        stages.append(stage)
    target='speed' if average_requested and not distance_requested else 'distance'
    unit='km/h' if target=='speed' else 'km'
    return execute_staged_motion(dict(model='staged_motion',target=target,stages=stages,output_unit=unit),en)


def execute_staged_motion(frame,en):
    try:
        pairs=[(canonical(stage['speed']),canonical(stage['time'])) for stage in frame['stages']]
    except (ValueError,ZeroDivisionError):
        return clarification(en,'Sprawdź zapis liczby w danych.','Check the numeric values.','valid_motion_values')
    if any(speed<0 or time<=0 for speed,time in pairs):
        return clarification(en,'Podaj nieujemne prędkości i dodatnie czasy obu odcinków.','Use nonnegative speeds and positive durations for both legs.','valid_motion_domain')
    distances=[speed*time/1000 for speed,time in pairs]
    hours=sum(time for _,time in pairs)/3600
    total=sum(distances)
    average=total/hours
    lines=[]
    for index,(stage,distance) in enumerate(zip(frame['stages'],distances),1):
        speed,time=stage['speed'],stage['time']
        lines.append(f"{'Leg' if en else 'Odcinek'} {index}: {speed['value']} {speed['unit']} × {time['value']} {time['unit']} → {distance} km")
    lines.extend([
        ('Total distance: ' if en else 'Łączna droga: ')+f'{total} km',
        ('Average speed: ' if en else 'Średnia prędkość: ')+f'{total} km ÷ ({hours} h) = {average} km/h',
    ])
    return dict(status='compound_math_result',answer='\n'.join(lines),compound_frame=frame,
                execution_record=dict(schema='tsi.compound-staged-motion/1',target=frame['target'],
                                      exact=str(average if frame['target']=='speed' else total),unit=frame['output_unit'],
                                      total_distance=dict(exact=str(total),unit='km'),
                                      average_speed=dict(exact=str(average),unit='km/h')),
                tool_chain=['quantity_roles','unit_conversion','exact_arithmetic','explanation'])


def correct_staged_task(app,frame,text,en):
    motion=frame['model']=='staged_motion'
    quantities=re.sub(r'\b(?:etap\w*|stage|odcink\w*|leg)\s+[12]\b','',text,flags=re.I)
    given,issues=read_quantities(quantities,'motion' if motion else 'flow')
    folded=fold(text)
    stage1=bool(re.search(r'\b(?:pierwsz\w*|first|(?:etap\w*|stage|odcink\w*|leg) 1)\b',folded))
    stage2=bool(re.search(r'\b(?:drug\w*|second|(?:etap\w*|stage|odcink\w*|leg) 2)\b',folded))
    initial=bool(re.search(r'\b(?:poczatkow\w*|initial|starting)\b',folded))
    if not issues and len(given)==1 and sum((stage1,stage2,initial))==1:
        role=next(iter(given))
        if not motion and initial and role=='volume':
            frame['initial']=given[role]
            return execute(app,frame,en)
        roles=('speed','time') if motion else ('flow','time')
        if not initial and role in roles and not any(
            re.search(TARGETS[other],folded) for other in MODELS['motion' if motion else 'flow'] if other!=role
        ):
            frame['stages'][int(stage2)][role]=given[role]
            return execute(app,frame,en)
    if motion:
        return clarification(en,'Wskaż odcinek i jedną prędkość lub czas z jednostką.','Specify the leg and one speed or duration with its unit.','leg_and_quantity')
    return clarification(en,'Wskaż objętość początkową albo etap i jedną daną z jednostką, np. „Zmień czas drugiego etapu na 3 min”.','Specify the initial volume or one quantity and its stage, e.g. “Change the duration of stage 2 to 3 min”.','stage_and_quantity')


CLOCK=r'(?<![\d:])(?P<hour>\d{1,2}):(?P<minute>\d{2})(?![\d:])'
DURATION=r'(?<![\w.,/+-])(\d{1,6})\s*(godz(?:\.|in\w*)?|hours?|hrs?|h|min(?:\.|ut\w*|utes?)?)(?!\w)'
DEPARTURE=r'\b(?:odje\w*|odlot\w*|wylatuj\w*|wyrusz\w*|startuje|depart\w*|leaves?)\b'
ARRIVAL=r'\b(?:dojedz\w*|dotrz\w*|przyjedz\w*|przyjazd\w*|przylot\w*|wyladuj\w*|arriv\w*)\b'
MONTHS='stycznia lutego marca kwietnia maja czerwca lipca sierpnia wrzesnia pazdziernika listopada grudnia'.split()


def calendar_arrival(frame,en):
    day,month,year=frame['day'],frame['month'],frame['year']
    try:
        start=datetime.combine(date(year or 2000,month,day),time(frame['hour'],frame['minute']))
        end=start+timedelta(minutes=frame['minutes'])
        if year is None:
            other=start.replace(year=2001)+timedelta(minutes=frame['minutes'])
            if (end.month,end.day)!=(other.month,other.day):
                raise ValueError
    except (ValueError,OverflowError):
        if year is None:
            return clarification(en,'Sprawdź datę i godzinę. Podaj rok, jeśli wynik zależy od lutego.',
                                 'Check the date and time. Supply the year if February affects the result.','valid_departure_or_year')
        return clarification(en,'Sprawdź datę, godzinę i czas podróży.','Check the departure date, clock time and duration.','valid_departure')
    if year is None:
        from si_dates import EN_M
        month_name=EN_M[end.month-1].capitalize() if en else MONTHS[end.month-1].replace('wrzesnia','września').replace('pazdziernika','października')
        label=f'{end.day} {month_name}'
        arrival=end.strftime('%m-%dT%H:%M')
    else:
        label=end.date().isoformat()
        arrival=end.isoformat(timespec='minutes')
    hour=end.strftime('%H:%M')
    hours,minutes=divmod(frame['minutes'],60)
    detail=f"{start:%H:%M} + {hours} h {minutes} min"
    answer=(f'Arrival: {label} at {hour}.\n{detail}.' if en else f'Przyjazd: {label} o {hour}.\n{detail}.')
    return dict(status='calculated',answer=answer,
                execution_record=dict(schema='tsi.calendar-arrival/1',arrival=arrival,year_specified=year is not None),
                compound_frame=frame)


def calendar_route(app,text,t,session,active,en):
    correction=active.get('frame',{}).get('model')=='calendar_arrival' and (
        re.match(r'^(?:jednak|zmien|poprawka|actually|change)\b',t) or re.match(DEPARTURE,t)
    ) and not re.search(ARRIVAL,t)
    new=re.search(DEPARTURE,t) and re.search(ARRIVAL,t)
    if not correction and not new:
        return None
    if new and not re.search(CLOCK,t) and not re.search(DURATION,t):
        return None
    if new:
        for key in (KEY,'numeric_active_v1','numeric_problem_v1'):
            app.store.state(session,key,{})
    clocks=list(re.finditer(CLOCK,t))
    if len(clocks)!=1:
        return clarification(en,'Podaj jedną godzinę odjazdu w formacie GG:MM.','Give one departure time in HH:MM.','departure_time')
    clock={key:int(value) for key,value in clocks[0].groupdict().items()}
    if clock['hour']>23 or clock['minute']>59:
        return clarification(en,'Podaj prawidłową godzinę odjazdu.','Provide a valid departure time.','departure_time')
    if correction:
        if not re.search(DEPARTURE,t) and not re.search(r'\b(?:godzin\w*|time)\b',t):
            return clarification(en,'Czy chodzi o zmianę godziny odjazdu?','Do you mean to change the departure time?','departure_time')
        if not re.fullmatch(r'(?:jednak\s+|actually\s+)?(?:odje\w*|wyrusz\w*|depart\w*|leaves?|zmien\s+godzine\s+odjazdu|change\s+(?:the\s+)?departure\s+time)\s*(?:o\s+|na\s+|at\s+|to\s+)?'+CLOCK+r'[.!? ]*',t):
            return clarification(en,'Podaj tylko nową godzinę odjazdu.','Provide only the new departure time.','departure_time')
        frame=dict(active['frame'],**clock)
    else:
        if re.search(r'\b(?:nie|not|stref\w*|timezone|time zones?|utc|opozni\w*|delay\w*)\b',t):
            return clarification(en,'Podaj ostateczną datę i godzinę odjazdu oraz czas podróży w jednej strefie czasowej.','Give the final departure date and time and the travel duration in one time zone.','travel_conditions')
        from si_dates import find_dates
        dates=find_dates(text)
        if len(dates)==1 and isinstance(dates[0][1],date):
            parsed=dates[0][1]
            day,month,year=parsed.day,parsed.month,parsed.year
        elif not dates and (match:=re.search(r'\b(\d{1,2})\s+('+'|'.join(MONTHS)+r')\b',t)):
            day,month,year=int(match[1]),MONTHS.index(match[2])+1,None
        else:
            return clarification(en,'Podaj jedną poprawną datę odjazdu, np. 2026-04-30.','Give one valid departure date, e.g. 2026-04-30.','departure_date')
        spans=list(re.finditer(DURATION,t))
        parts={}
        for part in spans:
            unit='minutes' if part[2].startswith('min') else 'hours'
            if unit in parts:
                return clarification(en,'Podaj jeden łączny czas podróży.','Give one total travel duration.','travel_duration')
            parts[unit]=int(part[1])
        duration_text=DURATION.replace(r'(?<![\w.,/+-])',r'(?<!\w)').replace(r'(\d{1,6})',r'[+-]?\d{1,6}(?:[.,/]\d+)?')
        if not parts or len(list(re.finditer(duration_text,t)))!=len(spans) or re.search(r'(?<!\w)[+-]\d+\s*(?:h|godz\w*|min\w*|hours?)\b|\b(?:dni|dzien|godzin\w* i pol|pol godziny|sekund\w*|seconds?|days?|weeks?)\b',t):
            return clarification(en,'Podaj łączny czas podróży w godzinach lub minutach.','Give the total travel duration in hours or minutes.','travel_duration')
        frame=dict(model='calendar_arrival',day=day,month=month,year=year,
                   minutes=60*parts.get('hours',0)+parts.get('minutes',0),**clock)
    result=calendar_arrival(frame,en)
    if result['status']=='calculated':
        app.store.state(session,KEY,dict(frame=frame,result=result))
    return result


WORK_DAYS=r'\b(?:dni\s+robocz\w*|dzien\s+roboczy|working\s+days?|business\s+days?)\b'
WORK_CHOICES=r'\b(?:poniedzial\w*\s*(?:[–—-]|do)\s*piat\w*|monday\s*(?:[–—-]|to|through)\s*friday|weekdays?|bez uwzgledniania swiat|ignoruj swieta|ignore holidays)\b'
POLISH_HOLIDAYS=r'\b(?:polsce|polski\w*\s+swiet\w*|polski\w*\s+kalend\w*|poland|polish holidays)\b'


def working_days_route(app,text,t,session,active,en):
    explicit=bool(re.search(WORK_DAYS,t))
    pending=active.get('frame',{}).get('model')=='working_days'
    weekdays=bool(re.search(WORK_CHOICES,t))
    poland=bool(re.search(POLISH_HOLIDAYS,t))
    if not explicit and not (pending and (weekdays or poland)):
        if pending:
            app.store.state(session,KEY,{})
        return None
    from si_dates import find_dates,holidays_pl

    if explicit:
        app.store.state(session,KEY,{})
        dates=[parsed for _,parsed,_ in find_dates(text)]
        shift=re.search(r'(?<![\d.,+/-])(\d{1,4})\s*'+WORK_DAYS,t)
        before=bool(re.search(r'\b(?:przed|before|wstecz|subtract|odejmij)\b',t))
        after=bool(re.search(r'\b(?:po|od|after|from|dodaj|add)\b',t))
        if len(dates)==1 and shift and (before or after) and not (before and after):
            mode='shift'
        elif len(dates)==2 and not shift:
            mode='count'
        else:
            return clarification(en,'Podaj dwie daty albo datę i liczbę dni roboczych przed nią lub po niej.',
                                 'Give two dates or a date and the number of business days before or after it.','working_days_dates')
        if not all(isinstance(value,date) for value in dates) or len(dates)==2 and dates[0]>dates[1]:
            return clarification(en,'Podaj poprawne daty w kolejności od wcześniejszej do późniejszej.',
                                 'Provide valid dates in chronological order.','working_days_dates')
        if mode=='count' and (dates[1]-dates[0]).days>36600:
            return clarification(en,'Podaj zakres do 100 lat.','Use a range of up to 100 years.','working_days_range')
        frame=dict(model='working_days',mode=mode,dates=[value.isoformat() for value in dates],
                   offset=int(shift[1])*(-1 if before else 1) if shift else None,
                   inclusive=bool(re.search(r'\b(?:wlacznie|inclusive)\b',t)))
        if mode=='shift' and frame['inclusive']:
            return clarification(en,'Przy przesuwaniu daty liczę od następnego lub poprzedniego dnia. Jeśli chcesz wliczyć początek, podaj zakres dwóch dat.',
                                 'Date shifts start on the next or previous day. To include the start, give a range with two dates.','working_days_inclusion')
    else:
        frame=active['frame']

    unknown_country=re.search(r'\b(?:w|in)\s+(?!polsce\b|poland\b|tym\b|roku\b)[a-z]{3,}\b',t)
    custom_calendar=re.search(r'\b(?:sobot\w*|grafik\w*|saturdays?|shift schedule)\b',t)
    if unknown_country or custom_calendar:
        return clarification(en,'Dostępne są poniedziałek–piątek oraz polski kalendarz świąt. Wybierz jeden z nich.',
                             'Available calendars are Monday–Friday and Polish public holidays. Choose one.','working_days_calendar')
    if weekdays==poland:
        app.store.state(session,KEY,dict(frame=frame))
        return clarification(en,'Liczyć poniedziałek–piątek czy pominąć również święta ustawowe w Polsce?',
                             'Count Monday to Friday, or also exclude Polish public holidays?','working_days_calendar')
    dates=[date.fromisoformat(value) for value in frame['dates']]
    if poland and min(dates).year<2025:
        return clarification(en,'Kalendarz polskich świąt w tym obliczeniu obsługuje daty od 2025 r.',
                             'Polish holiday counting in this calculation supports dates from 2025.','polish_calendar_year')
    holidays={}
    def is_workday(day):
        if poland and day.year not in holidays:
            holidays[day.year]={value for value,_ in holidays_pl(day.year)[0]}
        return day.weekday()<5 and day not in holidays.get(day.year,())

    day=dates[0]
    try:
        if frame['mode']=='shift':
            remaining=abs(frame['offset'])
            step=timedelta(days=-1 if frame['offset']<0 else 1)
            while remaining:
                day+=step
                remaining-=is_workday(day)
            if poland and day.year<2025:
                raise OverflowError
            value=day.isoformat()
            convention='dzień początkowy pominięty' if not en else 'start date excluded'
        else:
            first=0 if frame['inclusive'] else 1
            span=(dates[1]-day).days
            value=sum(is_workday(day+timedelta(days=i)) for i in range(first,span+1))
            convention=('obie daty włącznie' if frame['inclusive'] else 'początek pominięty, koniec włącznie') if not en else (
                'both dates included' if frame['inclusive'] else 'start excluded, end included')
    except OverflowError:
        return clarification(en,'Wynik wykracza poza obsługiwany kalendarz.','The result is outside the supported calendar.','working_days_range')
    basis=('poniedziałek–piątek z wyłączeniem polskich świąt ustawowych' if poland else 'poniedziałek–piątek') if not en else (
        'Monday–Friday excluding Polish public holidays' if poland else 'Monday–Friday')
    app.store.state(session,KEY,{})
    title=('Dni robocze' if frame['mode']=='count' else 'Data') if not en else ('Business days' if frame['mode']=='count' else 'Date')
    return dict(status='calculated',answer=f'{title}: {value}. ({basis}, {convention}.)',
                execution_record=dict(schema='tsi.working-days/1',value=value,calendar='PL' if poland else 'weekdays',request=frame))


def route(app,text,data,session):
    if data.get('use_material') or data.get('files') or data.get('paths'):return None
    from tsi_shared.goal_tools import ensure_math
    active=app.store.state(session,KEY) or {};t=fold(text).strip();en=data.get('response_language')=='en'
    result=working_days_route(app,text,t,session,active,en)
    if result is not None:
        return result
    result=calendar_route(app,text,t,session,active,en)
    if result is not None:
        return result
    if active.get('frame',{}).get('model')=='calendar_arrival':
        if re.fullmatch(r'(?:wyjasnij wynik|dlaczego|explain the result|why)[?.! ]*',t):
            return calendar_arrival(active['frame'],en)
        app.store.state(session,KEY,{})
        active={}
    student=re.match(r'(?is)^\s*(?:sprawdź|sprawdz|check)\s+(?:moje rozwiązanie|moje rozwiazanie|my solution)\s*:\s*(.+)',text)
    if active and student:
        from math_request_tools import equation_audit
        # Compare the student's formulation to the task before auditing later steps.
        seed='x='+active['result']['execution_record']['exact']
        result=equation_audit(app,('Audit equations for x>=0:\n' if en else 'Audyt równań dla x>=0:\n')+seed+'\n'+student[1],data,session)
        if result and result.get('audit_result'):
            result['task_audit']=dict(reference_equation=seed,student_line_offset=1,task_frame=active['frame'])
            first=result.get('first_invalid_step')
            if first is not None:
                result['first_invalid_student_line']=first-1
                result['answer']=re.sub(r'^(?:Pierwszy błędny krok:|First invalid step:)\s*\d+\.\s*','',result['answer'])
                result['answer']=('First incorrect student line: ' if en else 'Pierwszy błędny wiersz rozwiązania ucznia: ')+str(first-1)+'.\n'+result['answer']
            result['answer']=('Here x is the task result in ' if en else 'Tutaj x oznacza wynik zadania w ')+active['frame']['output_unit']+'.\n'+result['answer']
        return result
    if active and re.fullmatch(r'(?:wyjasnij (?:wynik|obliczenie)|dlaczego(?: taki wynik)?|explain (?:the )?(?:result|calculation)|why)\s*[?.!]*',t):
        return execute(app,copy.deepcopy(active['frame']),en)
    correction=bool(re.match(r'^(?:zmien\b|jednak\b|change\b|actually\b|poprawka\s*:)',t))
    if active and active['frame']['model']=='staged_motion':
        correction=correction or bool(re.match(r'^(?:pierwszy|drugi) odcinek (?:trwal|trwa|mial)\b|^(?:the )?(?:first|second) leg (?:lasted|took|was)\b',t))
    if correction and not active and re.match(r'^(?:zmien|change)\s+(?:the\s+)?(?:czas|time|predkosc\w*|speed|drog\w*|distance|mas[ae]|mass|gestosc|density|objetosc|volume|przeplyw|flow)\s+(?:na|to)\s*'+NUM,t):
        return clarification(en,'Którego zadania dotyczy ta zmiana? Podaj treść lub dane zadania.','Which task does this change refer to? Supply its statement or data.','active_math_task')
    if correction and active:
        if active['frame']['model'] in ('staged_flow','staged_motion'):
            ensure_math()
            result=correct_staged_task(app,copy.deepcopy(active['frame']),text,en)
            if result['status']=='compound_math_result':
                app.store.state(session,KEY,dict(frame=result['compound_frame'],result=result))
            return result
        ensure_math();givens,issues=read_quantities(text,active['frame']['model'])
        if issues or len(givens)!=1:return clarification(en,'Wskaż jedną daną z jednostką, np. „Zmień czas na 25 minut”.','Specify one given quantity with its unit, e.g. change the time to 25 minutes.','one_quantity_with_unit')
        role=next(iter(givens))
        named=[candidate for candidate in MODELS[active['frame']['model']] if re.search(TARGETS[candidate],t)]
        if named and named!=[role]:
            return clarification(en,'Jednostka nie pasuje do wskazanej danej.','The unit does not match the named quantity.','matching_quantity_unit')
        if role==active['frame']['target']:return clarification(en,'To szukana wielkość. Którą daną chcesz zmienić?','That is the unknown quantity. Which given value should change?','given_to_change')
        frame=copy.deepcopy(active['frame']);frame['givens'][role]=givens[role]
        result=execute(app,frame,en)
        if result['status']=='compound_math_result':app.store.state(session,KEY,dict(frame=frame,result=result))
        return result
    motion=bool(re.search(r'\b(?:rowerzyst\w*|jedzie|pokona\w*|przebyl\w*|ruch\w*|predkosc\w*|speed|cyclist|travels?|distance)\b',t))
    if re.match(r'^(?:co to|czym jest|what is|define)\b',t):
        app.store.state(session,KEY,{})
        return None
    if not re.search(NUM,t) and not re.search(r'\b(?:oblicz|policz|wyznacz|calculate|find)\b',t):
        app.store.state(session,KEY,{})
        return None
    density=bool(re.search(TARGETS['density'],t))
    flow=bool(re.search(TARGETS['flow'],t) or re.search(r'\b(?:napelnia\w*|fills?|filling|pomp\w*|pump\w*)\b',t))
    staged_flow=flow and (re.search(FIRST_STAGE,text,re.I) or re.search(SECOND_STAGE,text,re.I))
    staged_motion=motion and not density and re.search(SECOND_STAGE,text,re.I)
    if staged_flow or staged_motion:
        ensure_math()
        for key in (KEY,'numeric_active_v1','numeric_problem_v1'):
            app.store.state(session,key,{})
        result=read_staged_flow(text,en) if staged_flow else read_staged_motion(text,en)
        if result['status']=='compound_math_result':
            app.store.state(session,KEY,dict(frame=result['compound_frame'],result=result))
        return result
    model='density' if density else 'flow' if flow else 'motion' if motion else None
    if model is None:
        # Standalone equation audits and unit requests may still refer to this task.
        if not re.match(r'^(?:audyt|audit|sprawdz|check)\b',t):app.store.state(session,KEY,{})
        return None
    app.store.state(session,KEY,{})
    ensure_math()
    if model!='motion' and re.search(r'\b(?:nie|not|bez|zmienn\w*|variable|wyciek\w*|leak\w*)\b',t):
        return clarification(en,'Doprecyzuj warunki zależności i wskaż, które dane obowiązują.','Clarify the conditions and specify which quantities apply.','relation_conditions')
    if model=='motion' and re.search(r'\b(?:nie|not|przyspiesz\w*|accelera\w*|hamuj\w*|brak|bez)\b',t):
        return clarification(en,'Ten model wymaga ruchu ze stałą prędkością. Doprecyzuj warunki.','This model requires constant speed. Clarify the conditions.','uniform_motion_conditions')
    clauses=[c.strip() for c in re.split(r'[?!;]|\.(?=\s|$)',text) if c.strip()]
    cues=r'\b(?:jak\w*|ile|oblicz|policz|wyznacz|what|how|calculate|find)\b'
    queries=[c for c in clauses if re.search(cues,fold(c))]
    raw_question=queries[-1] if queries else clauses[-1] if clauses else text
    question=fold(raw_question)
    # Data in the same clause may mention other roles after the question's object.
    number=re.search(NUM,question)
    target_phrase=question[:number.start()] if number else question
    targets=[role for role in MODELS[model] if re.search(TARGETS[role],target_phrase)]
    if len(targets)!=1:
        names=', '.join(LABELS[role][en] for role in MODELS[model])
        return dict(status='needs_clarification',answer=('Which quantity is unknown: ' if en else 'Której wielkości szukasz: ')+names+'?',missing=['target'])

    target=targets[0];givens,issues=read_quantities(text,model)
    if issues:return dict(**clarification(en,'Nie przypisałem jednoznacznie wszystkich liczb i jednostek. Doprecyzuj dane.','Not all numbers and units have unambiguous roles. Clarify the data.','unambiguous_quantities'),reading_issues=issues)
    if target in givens:return clarification(en,'Szukana wielkość ma już podaną wartość. Czy mam ją sprawdzić, czy szukać innej?','The requested quantity already has a value. Should I check it or find a different quantity?','unknown_target')
    unit=('km' if givens.get('speed',{}).get('unit') in ('km/h','kilometry na godzine') else 'm') if target=='distance' else DEFAULT_UNITS[target]
    explicit=re.search(r'\b(?:w|in)\s+(.+?)\s*[?.!]*$',raw_question,re.I)
    if explicit and re.search(NUM,explicit[1]):
        explicit=None
    if explicit:
        from math_request_tools import resolve_unit
        from physical_units import KINDS as unit_kinds,UnitError
        try:resolved,unit=resolve_unit(explicit[1])
        except UnitError:return clarification(en,'Nie rozpoznałem jednostki wyniku. Podaj jej nazwę lub symbol.','I did not recognize the result unit. Supply its name or symbol.','result_unit')
        expected=unit_kinds[KINDS[target]]
        if resolved.dimensions!=expected:return clarification(en,'Jednostka wyniku nie pasuje do szukanej wielkości.','The requested result unit has the wrong dimension.','result_unit')
    frame=dict(model=model,target=target,givens=givens,output_unit=unit)
    app.store.state(session,'numeric_active_v1',{});app.store.state(session,'numeric_problem_v1',{})
    result=execute(app,frame,en)
    if result['status']=='compound_math_result':app.store.state(session,KEY,dict(frame=frame,result=result))
    else:app.store.state(session,KEY,{})
    return result
