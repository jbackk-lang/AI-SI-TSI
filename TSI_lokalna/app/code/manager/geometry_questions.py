"""Recognise elementary geometry questions, not just word highlights."""
import re
from fractions import Fraction
from physical_units import plain
from meaning_lexicon import read

LABELS={'chord':'cięciwa','diameter':'średnica','disk':'koło','circle':'okrąg','radius':'promień','center':'środek',
 'segment':'odcinek','point':'punkt','line':'prosta','ray':'półprosta','angle':'kąt','square':'kwadrat','rectangle':'prostokąt',
 'rhombus':'romb','parallelogram':'równoległobok','trapezoid':'trapez','quadrilateral':'czworokąt','triangle':'trójkąt','polygon':'wielokąt'}

def chord_counterexample():
    a=(Fraction(1),Fraction(0));b=(Fraction(0),Fraction(1));o=(Fraction(0),Fraction(0))
    determinant=(b[0]-a[0])*(o[1]-a[1])-(b[1]-a[1])*(o[0]-a[0])
    assert sum(v*v for v in a)==1 and sum(v*v for v in b)==1 and determinant!=0
    return {'kind':'circle_chord','radius':'1','center':['0','0'],'a':['1','0'],'b':['0','1'],
            'endpoints_on_circle':True,'center_on_chord':False,'verified':True}

def answer(text):
    if not isinstance(text,str) or not 1<=len(text.strip())<=1000:return None
    concepts=read()['concepts'];excluded={'include','exclude','negation','revision'}
    forms={plain(form):key for key,entry in concepts.items() if key not in excluded for form in entry['forms']}
    def concept(phrase):
        phrase=plain(phrase).strip()
        if phrase in forms:return forms[phrase]
        for suffix in (' okregu',' kola'):
            if phrase.endswith(suffix):
                key=forms.get(phrase[:-len(suffix)])
                if key in ('chord','diameter','radius','center'):return key
        return None
    def definition(key):return {'concept':key,'label':LABELS.get(key,concepts[key]['forms'][0]),'meaning':concepts[key]['meaning']}
    from question_structure import questions as split_questions,circle_definition
    from geometry_properties import worksheet_questions
    parts=worksheet_questions(text) or split_questions(text)
    if not parts or not re.match(r'\s*(?:czy\b|czym\b|jaka\b|co\s+to\b)',plain(parts[0])):return None
    if not any(re.search(r'\b'+re.escape(form)+r'\b',plain(text)) for form in forms):return None
    questions=parts;answers=[];issues=[]
    for question in questions:
        from geometry_properties import answer as property_answer
        proposition=property_answer(question)
        if proposition:
            if proposition.get('truth') is None:
                issues.append(proposition['reply']);continue
            answers.append(dict(proposition,question=question));continue
        from geometry_relation_reader import classify
        learned=classify(question)
        if learned:
            keys=list(dict.fromkeys([learned['frame']['subject'],learned['frame']['object']]))
            answers.append(dict(learned,question=question,kind='learned_relation',definitions=[definition(key) for key in keys]))
            continue
        t=plain(question).rstrip('.! ').strip()
        from question_structure import strict_chord_relation
        definition_result=circle_definition(t) or strict_chord_relation(t)
        if definition_result:
            answers.append(dict(definition_result,question=question));continue
        m=re.fullmatch(r'czy (?:kazdy|kazda|kazde|wszystkie|wszyscy) (.+?) (?:jest|sa) (.+)',t)
        if m:
            source,target=concept(m[1]),concept(m[2])
            if source is None or target is None:
                issues.append('Wskaż dwa znane pojęcia do porównania: „'+question+'”.');continue
            row={'question':question,'kind':'universal','definitions':[definition(source),definition(target)]}
            if source==target:row.update(truth=True,reply='Tak — jest to to samo pojęcie.')
            elif (source,target)==('chord','diameter'):
                row.update(truth=False,reply='Nie. Średnica jest cięciwą przechodzącą przez środek okręgu; inne cięciwy nie muszą przechodzić przez środek.',witness=chord_counterexample())
            elif (source,target)==('diameter','chord'):
                row.update(truth=True,reply='Tak. Każda średnica jest cięciwą, ponieważ oba jej końce leżą na okręgu.',proof='definition')
            else:
                from figure_geometry import PARENTS,implication
                if source in PARENTS and target in PARENTS:
                    proof=implication(source,target);row.update(truth=proof['truth'],reply=proof['explanation'],proof=proof)
                elif (source,target) in (('chord','segment'),('diameter','segment'),('radius','segment'),('side','segment')):
                    row.update(truth=True,reply='Tak — wynika to z definicji tego odcinka.',proof='definition')
                else:
                    row.update(truth=None,reply='Mam definicje tych pojęć, ale nie mam jeszcze sprawdzonego rozstrzygnięcia tej zależności.')
            answers.append(row);continue
        m=re.fullmatch(r'(?:czym rozni sie (.+?) od (.+)|jaka jest roznica miedzy (.+?) a (.+))',t)
        if m:
            left,right=(m[1],m[2]) if m[1] else (m[3],m[4]);a,b=concept(left),concept(right)
            if a is None or b is None:issues.append('Nie rozpoznano obu porównywanych pojęć: „'+question+'”.');continue
            reply='Porównaj definicje obu pojęć poniżej.'
            if {a,b}=={'disk','circle'}:reply='Koło obejmuje wnętrze wraz z brzegiem. Okrąg jest samym brzegiem koła: nie zawiera jego wnętrza.'
            if {a,b}=={'chord','diameter'}:reply='Cięciwa łączy dwa punkty okręgu. Średnica jest szczególną cięciwą, która przechodzi przez środek.'
            answers.append({'question':question,'kind':'difference','reply':reply,'definitions':[definition(a),definition(b)]});continue
        m=re.fullmatch(r'(?:co to(?: jest)?|czym jest) (.+)',t)
        if m and concept(m[1]):
            key=concept(m[1]);answers.append({'question':question,'kind':'definition','reply':concepts[key]['meaning'],'definitions':[definition(key)]});continue
        issues.append('Nie rozpoznano całego pytania: „'+question+'”. Nie pomijam tego fragmentu.')
    return {'task_kind':'geometry_concepts','status':'answered' if answers and not issues else 'partly_answered' if answers else 'needs_clarification',
            'answers':answers,'issues':issues,'method':'typed_concept_questions_and_verified_relations','learned_language_model':any(row.get('reader')=='learned_geometry_relation_reader' for row in answers),
            'scope':'Definicje, zależności i sprawdzone kontrprzykłady.'}
