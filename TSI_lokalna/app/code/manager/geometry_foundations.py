"""Foundations: explicit definitions, learned description reader, exact teacher.

Neural recognition and rule-based geometric verification are reported separately.
"""
import json,re
from pathlib import Path
import sympy as s
from physical_units import parse_unit,dim

ROOT=Path(__file__).parent
CONCEPTS={
'point':{'name':'Punkt','definition':'Określa położenie. Nie ma długości, szerokości ani grubości.','contrast':'Narysowana kropka jest oznaczeniem punktu, nie jego rzeczywistym rozmiarem.'},
'line':{'name':'Prosta','definition':'Biegnie prosto bez ograniczenia w obu kierunkach. Nie ma końców.','contrast':'Fragment narysowany na kartce nie oznacza, że prosta ma końce.'},
'ray':{'name':'Półprosta','definition':'Ma punkt początkowy i biegnie prosto bez ograniczenia w jednym kierunku.','contrast':'Ma jeden początek; nie jest odcinkiem z dwoma końcami.'},
'segment':{'name':'Odcinek','definition':'Prosty fragment ograniczony dwoma punktami końcowymi. Ma skończoną długość.','contrast':'Odcinek AB i BA to ten sam odcinek; jego długość jest nieujemna.'},
'angle':{'name':'Kąt','definition':'Jego ramiona są półprostymi o wspólnym początku, zwanym wierzchołkiem.','contrast':'Długość narysowanych ramion nie określa miary kąta.'}}

def number(value):
    text=str(value).strip().replace(',','.')
    if not re.fullmatch(r'-?\d{1,8}(?:\.\d{1,6})?',text):raise ValueError('Podaj skończoną liczbę; do 8 cyfr i 6 miejsc po przecinku.')
    return s.Rational(text)

def point(value):
    if not isinstance(value,list) or len(value)!=2:raise ValueError('Punkt ma dwie współrzędne [x, y].')
    return tuple(number(item) for item in value)

def describe(text):
    from foundation_reader import classify
    result=classify(text)
    if result.get('concept') in CONCEPTS:result['meaning']=CONCEPTS[result['concept']]
    return result

def lesson():
    report=json.loads((ROOT/'foundation_artifacts/report.json').read_text(encoding='utf-8'))
    return {'title':'Podstawy przed wzorami','concepts':CONCEPTS,'stages':[
        {'id':1,'name':'Punkt, prosta, półprosta, odcinek, kąt','status':'qualified_controlled_reader' if report['qualified'] else 'reader_not_qualified'},
        {'id':2,'name':'Kąty, równoległość, prostopadłość','status':'trained_reader_of_exact_predicates'},
        {'id':3,'name':'Odległość, położenie, przynależność','status':'exact_teacher_available_not_neural_mastery'},
        {'id':4,'name':'Figury i ich własności','status':'not_trained'},
        {'id':5,'name':'Obwód, pole, jednostki','status':'not_trained'}],
        'results':{'train_n':288,'dev_n':report['dev']['n'],'dev_correct':report['dev']['correct'],'reserved_n':report['reserved']['n'],'reserved_correct':report['reserved']['correct'],'baseline_dev':report['baseline_dev'],'qualified':report['qualified']},
        'scope':report['scope'],'neural_training':True,'automatic_promotion':False}

def verify(request):
    task=request.get('task')
    if task=='distance':
        a,b=point(request.get('a')),point(request.get('b'));value=s.sqrt(sum((x-y)**2 for x,y in zip(a,b)))
        unit=request.get('unit','cm');parsed=parse_unit(unit)
        if parsed.dimensions!=dim(1) or parsed.offset:raise ValueError('Współrzędne wymagają jednostki długości.')
        return {'task':task,'result':str(value),'unit':unit,'explanation':'Odległość jest nieujemna. Zamiana A z B nie zmienia długości. Współrzędne traktujemy w jednej wybranej jednostce.','method':'exact_geometric_teacher','neural_result':False}
    if task=='point_on_segment':
        a,b,p=point(request.get('a')),point(request.get('b')),point(request.get('p'));u=(b[0]-a[0],b[1]-a[1]);v=(p[0]-a[0],p[1]-a[1]);cross=u[0]*v[1]-u[1]*v[0]
        bounds=all(min(x,y)<=z<=max(x,y) for x,y,z in zip(a,b,p));belongs=cross==0 and bounds
        return {'task':task,'result':bool(belongs),'collinear':bool(cross==0),'between_endpoints':bool(bounds),'explanation':'Punkt musi leżeć na tej samej prostej i między końcami, łącznie z końcami. Sama współliniowość nie wystarcza.','method':'exact_geometric_teacher','neural_result':False}
    if task=='line_relation':
        a,b,c,d=[point(request.get(key)) for key in ('a','b','c','d')];u=(b[0]-a[0],b[1]-a[1]);v=(d[0]-c[0],d[1]-c[1])
        if u==(0,0) or v==(0,0):raise ValueError('Dwa różne punkty są potrzebne do określenia prostej.')
        cross=u[0]*v[1]-u[1]*v[0];dot=u[0]*v[0]+u[1]*v[1];same=(c[0]-a[0])*u[1]-(c[1]-a[1])*u[0]==0
        relation='coincident' if cross==0 and same else 'parallel' if cross==0 else 'perpendicular' if dot==0 else 'intersecting'
        return {'task':task,'result':relation,'explanation':'Rozróżniamy różne proste równoległe i proste pokrywające się. Prostopadłe przecinają się pod kątem prostym.','method':'exact_geometric_teacher','neural_result':False}
    if task=='angle':
        value=number(request.get('degrees'))
        if not 0<=value<=360:raise ValueError('Podaj kąt od 0 do 360 stopni.')
        kind='zerowy' if value==0 else 'ostry' if value<90 else 'prosty' if value==90 else 'rozwarty' if value<180 else 'półpełny' if value==180 else 'wklęsły' if value<360 else 'pełny'
        return {'task':task,'result':kind,'degrees':str(value),'explanation':'Miara kąta zależy od rozwarcia, a nie od długości kresek na rysunku.','method':'exact_geometric_teacher','neural_result':False}
    raise ValueError('Nieobsługiwany sprawdzian podstaw geometrii.')

def run(request):
    if request.get('action')=='physics':
        from physics_teacher import run as physics
        return physics(request)
    if request.get('action') in ('geometry_teacher','geometry_teacher_schema','geometry_steps'):
        from geometry_teacher import run as teacher
        return teacher(request)
    if request.get("action") in ("lesson_withdraw","lesson_reset","lesson_backups","lesson_restore"):
        from correction_admin import action
        return action(request)
    if request.get('action') in ('memory_status','memory_lookup','memory_resolve','memory_backup'):
        from durable_memory import action
        return action(request)
    if request.get('action') in ('learning_status','learning_toggle','learning_check','learning_rollback','learning_geometry_toggle'):
        from continuous_learning import action
        return action(request)
    if request.get('action') in ('lesson_list','lesson_add','lesson_assign','lesson_export'):
        from learning_cases import run as lessons
        return lessons(request)
    if request.get('action')=='semantic_matrix':
        from semantic_matrix import run as matrix
        result=matrix(request)
        if request.get('mode')=='auto' and not result.get('rows'):
            from continuous_learning import infer
            learned=infer(request.get('text',''))
            if learned:return learned
        return result
    if request.get('action') in ('trigonometry','trig_schema','trig_describe'):
        from trig_course import run as trig
        return trig(request)
    if request.get('action')=='geometry_story':
        from geometry_stories import run as story
        return story(request)
    if request.get('action') in ('geometry_measure','geometry_named'):
        from geometry_measurements import run as measure
        return measure(request)
    if request.get('action') in ('figure_schema','figure_parts','parts_describe','figure_classify','figure_implication'):
        from figure_course import run as figures
        return figures(request)
    if request.get('action') in ('relation','relation_report'):
        from angle_relations import run as relation
        data=dict(request)
        if data['action']=='relation_report':data['action']='report'
        return relation(data)
    if request.get('action')=='describe':return describe(request.get('text',''))
    if request.get('action')=='verify':return verify(request)
    return lesson()
