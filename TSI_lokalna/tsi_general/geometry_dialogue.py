import json,re
from fractions import Fraction
from functools import lru_cache

STATE='triangle_dialogue_087'

@lru_cache(maxsize=2)
def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


AREA_STATE = 'triangle_area_dialogue'
NUMBER = r'(\d{1,8}(?:[.,]\d{1,8})?)'

def area_reply(app, q, data, session):
    from math import radians, sin

    state = app.store.state(session, AREA_STATE) or {}
    profile = data['_memory_profile']
    if state.get('profile') != profile:
        state = {}
    parse = lambda value: float(value.replace(',', '.'))
    fmt = lambda value: f'{value:.10g}'.replace('.', ',')
    base = re.search(r'podstaw\w*(?: trójkąta)? (?:ma |wynosi )?'+NUMBER+r'\s*(cm|mm|m)\b',q)
    height = re.search(r'wysokoś\w*(?: do niej)? (?:ma |wynosi )?'+NUMBER+r'\s*(cm|mm|m)\b',q)
    sides = re.search(r'boki\s+(?:mają\s+)?'+NUMBER+r'\s*(cm|mm|m)?\s+i\s+'+NUMBER+r'\s*(cm|mm|m)\b',q)
    angle = re.search(r'kąt (?:między nimi|między bokami) (?:ma |wynosi )?'+NUMBER+r'\s*(?:°|stopni)',q)
    previous = None
    if 'trójkąt' in q and re.search(r'\bpole\b',q) and (base and height or sides):
        state = dict(profile=profile)
        if base and height:
            if base[2]!=height[2]:
                return dict(status='needs_clarification',answer_language='pl',answer='Podaj podstawę i wysokość w tej samej jednostce.')
            state.update(base=parse(base[1]),height=parse(height[1]),unit=base[2])
        else:
            if sides[2] and sides[2]!=sides[4]:
                return dict(status='needs_clarification',answer_language='pl',answer='Podaj oba boki w tej samej jednostce.')
            state.update(sides=[parse(sides[1]),parse(sides[3])],unit=sides[4])
    elif height and 'base' in state and re.search(r'pomyl|popraw|zmień|teraz',q):
        if height[2]!=state['unit']:
            return dict(status='needs_clarification',answer_language='pl',answer='Podaj wysokość w jednostce użytej dla podstawy.')
        previous=state.get('area')
        state['height']=parse(height[1])
    elif angle and state.get('pending'):
        pass
    elif 'area' in state and re.fullmatch(r'dlaczego dzielisz przez (?:dwa|2)',q):
        return dict(status='geometry_followup',answer_language='pl',answer='Dwie kopie trójkąta tworzą równoległobok o tej samej podstawie i wysokości. Pole jednego trójkąta to połowa jego pola.')
    elif 'previous' in state and re.search(r'pole przed zmianą',q):
        before=state['previous']
        delta=state['area']-before
        change=f'wzrosło o {fmt(delta)}' if delta>0 else f'zmalało o {fmt(-delta)}' if delta<0 else 'nie zmieniło się'
        unit=state['unit']+'²'
        return dict(status='geometry_followup',answer_language='pl',answer=f'Pole przed zmianą wynosiło {fmt(before)} {unit}. Pole {change}'+(f' {unit}.' if delta else '.'))
    else:
        return None
    if 'base' in state:
        a,b=state['base'],state['height']
        factor=1
        expression=f'{fmt(a)} × {fmt(b)} ÷ 2'
    else:
        a,b=state['sides']
        theta=parse(angle[1]) if angle else None
        if a>0 and b>0 and (theta is None or not 0<theta<180):
            state['pending']=True
            app.store.state(session, AREA_STATE, state)
            return dict(status='needs_clarification',answer_language='pl',answer=f'Znam boki {fmt(a)} i {fmt(b)} {state["unit"]}. Ile wynosi kąt między nimi? Podaj kąt większy od 0° i mniejszy od 180°.')
        factor=sin(radians(theta)) if theta is not None else 0
        expression=f'{fmt(a)} × {fmt(b)} × sin({fmt(theta or 0)}°) ÷ 2'
    if a<=0 or b<=0:
        return dict(status='needs_clarification',answer_language='pl',answer='Długości muszą być większe od zera.')
    area=a*b*factor/2
    state.update(area=area,pending=False)
    if previous is not None:
        state['previous']=previous
    app.store.state(session, AREA_STATE, state)
    unit=state['unit']+'²'
    claim=re.search(r'pole trójkąta wynosi '+NUMBER,q)
    prefix=f'Podane pole {fmt(parse(claim[1]))} {unit} jest błędne. ' if claim and abs(parse(claim[1])-area)>1e-9 else ''
    return dict(status='geometry_followup',answer_language='pl',answer=f'{prefix}Pole = {expression} = {fmt(area)} {unit}.')

def reply(app,text,data,session):
    if data.get('mode','auto')!='auto' or data.get('use_material') or data.get('response_language')=='en':
        return None
    q=text.strip().casefold().rstrip('?.!').strip()
    area = area_reply(app, q, data, session)
    if area is not None:
        return area
    state=app.store.state(session,STATE) or {}
    if state.get('profile')!=data['_memory_profile']:
        return None
    if re.fullmatch(r'(?:jak zmieniło się pole(?: po korekcie)?|porównaj pole przed i po korekcie|o ile zmieniło się pole)',q):
        previous=state.get('previous_triangle')
        if previous is None:
            answer='Najpierw popraw współrzędne wierzchołka, żebym mógł porównać pole przed i po korekcie.'
        else:
            before=Fraction(previous['area'])
            after=Fraction(state['triangle']['area'])
            delta=after-before
            change=(f'Pole wzrosło o {delta}.' if delta>0 else
                    f'Pole zmalało o {-delta}.' if delta<0 else 'Pole się nie zmieniło.')
            answer=f'Przed korektą pole wynosiło {before}, po korekcie wynosi {after}. {change}'
            if state['triangle']['kind']=='zdegenerowany':
                answer+=' Po korekcie punkty nie tworzą trójkąta.'
        return dict(status='geometry_followup',answer_language='pl',answer=answer,geometry_intent='area_comparison')
    if re.fullmatch(r'(?:jak zmienił się obwód(?: po korekcie)?|porównaj obwód przed i po korekcie|o ile zmienił się obwód)',q):
        from math import fsum, sqrt

        previous=state.get('previous_triangle')
        current=state['triangle']
        if previous is None:
            answer='Najpierw popraw współrzędne wierzchołka, żebym mógł porównać obwód.'
        elif previous['perimeter'] is None or current['perimeter'] is None:
            answer='Porównanie obwodów wymaga dwóch trójkątów. Przed korektą lub po niej punkty nie tworzą trójkąta.'
        else:
            before,after=previous['perimeter'],current['perimeter']
            answer=f'Przed korektą obwód wynosił {before}, po korekcie wynosi {after}. '
            if before.isdecimal() and after.isdecimal():
                delta=int(after)-int(before)
                answer+=f'Zmiana obwodu wynosi {delta:+d}.' if delta else 'Obwód się nie zmienił.'
            elif sorted(previous['squared_sides'])==sorted(current['squared_sides']):
                answer+='Obwód się nie zmienił.'
            else:
                delta=fsum([sqrt(v) for v in current['squared_sides']]+[-sqrt(v) for v in previous['squared_sides']])
                answer+=f'Zmiana obwodu wynosi około {delta:+.6g}.'
        return dict(status='geometry_followup',answer_language='pl',answer=answer,geometry_intent='perimeter_comparison')
    if q in ('cofnij korektę', 'cofnij ostatnią korektę', 'cofnij zmianę wierzchołka'):
        previous = state.get('previous_triangle')
        if previous is None:
            answer = 'W tej analizie nie ma korekty do cofnięcia.'
        else:
            app.store.state(session, STATE, dict(profile=data['_memory_profile'], triangle=previous,
                                                 redo_triangle=state['triangle']))
            answer = f"Przywróciłem trójkąt sprzed ostatniej korekty. Pole wynosi {previous['area']}."
            if previous['kind'] == 'zdegenerowany':
                answer = 'Przywróciłem poprzednie współrzędne. Punkty nie tworzą trójkąta, a pole wynosi 0.'
        return dict(status='geometry_followup', answer_language='pl', answer=answer, geometry_intent='undo')
    if q in ('ponów korektę', 'ponów ostatnią korektę', 'ponów zmianę wierzchołka'):
        restored = state.get('redo_triangle')
        if restored is None:
            answer = 'W tej analizie nie ma korekty do ponowienia.'
        else:
            app.store.state(session, STATE, dict(profile=data['_memory_profile'], triangle=restored,
                                                 previous_triangle=state['triangle']))
            answer = f"Ponowiłem korektę wierzchołka. Pole wynosi {restored['area']}."
            if restored['kind'] == 'zdegenerowany':
                answer = 'Ponowiłem korektę. Punkty nie tworzą trójkąta, a pole wynosi 0.'
        return dict(status='geometry_followup', answer_language='pl', answer=answer, geometry_intent='redo')
    if re.fullmatch(r'jak (?:zmieniło się|przesunęło się) ortocentrum(?: po korekcie)?|porównaj ortocentrum przed i po korekcie|o ile przesunęło się ortocentrum', q):
        previous = state.get('previous_triangle')
        if previous is None:
            answer = 'Najpierw popraw współrzędne wierzchołka, żebym mógł porównać ortocentrum.'
        else:
            before = previous['orthocenter']
            after = state['triangle']['orthocenter']
            if before is None or after is None:
                answer = 'Porównanie wymaga dwóch ortocentrów. Przy współliniowych lub pokrywających się punktach ortocentrum jest nieokreślone.'
            else:
                dx, dy = (Fraction(new)-Fraction(old) for old,new in zip(before,after))
                answer = f'Przed korektą H = ({", ".join(before)}), po korekcie H = ({", ".join(after)}). '
                answer += f'Przesunięcie (Δx, Δy) = ({dx}, {dy}).' if dx or dy else 'Ortocentrum pozostało w tym samym punkcie.'
        return dict(status='geometry_followup',answer_language='pl',answer=answer,geometry_intent='orthocenter_comparison')
    if re.fullmatch(r'(?:jak zmienił się okrąg opisany(?: po korekcie)?|porównaj okrąg opisany przed i po korekcie)', q):
        previous = state.get('previous_triangle')
        if previous is None:
            answer = 'Najpierw popraw współrzędne wierzchołka, żebym mógł porównać okręgi opisane.'
        else:
            before = previous['circumcircle']
            after = state['triangle']['circumcircle']
            if before is None or after is None:
                answer = 'Przy współliniowych lub pokrywających się wierzchołkach okrąg opisany jest nieokreślony.'
            else:
                dx, dy = (Fraction(new)-Fraction(old) for old,new in zip(before['center'], after['center']))
                old_square, new_square = (Fraction(circle['radius_squared']) for circle in (before, after))
                change = ('Promień wzrósł.' if new_square > old_square else
                          'Promień zmalał.' if new_square < old_square else 'Promień się nie zmienił.')
                answer = (f"Środek przed korektą ({', '.join(before['center'])}), po korekcie ({', '.join(after['center'])}). "
                          f'Przesunięcie (Δx, Δy) = ({dx}, {dy}). '
                          f'Promień przed korektą √({old_square}), po korekcie √({new_square}). {change}')
        return dict(status='geometry_followup', answer_language='pl', answer=answer,
                    geometry_intent='circumcircle_comparison')
    if re.fullmatch(r'(?:jak zmienił się okrąg wpisany(?: po korekcie)?|porównaj okrąg wpisany przed i po korekcie)', q):
        previous = state.get('previous_triangle')
        if previous is None:
            answer = 'Najpierw popraw współrzędne wierzchołka, żebym mógł porównać okręgi wpisane.'
        else:
            before = previous['incircle']
            after = state['triangle']['incircle']
            if before is None or after is None:
                answer = 'Przy współliniowych lub pokrywających się wierzchołkach okrąg wpisany jest nieokreślony.'
            else:
                answer = (f"Środek przed korektą ({', '.join(before['center'])}), po korekcie ({', '.join(after['center'])}). "
                          f"Promień przed korektą {before['radius']}, po korekcie {after['radius']}.")
                if '√' not in before['radius']+after['radius']:
                    change = Fraction(after['radius'])-Fraction(before['radius'])
                    answer += f' Zmiana promienia wynosi {change}.' if change else ' Promień się nie zmienił.'
                elif (previous['area'] == state['triangle']['area'] and
                      sorted(previous['squared_sides']) == sorted(state['triangle']['squared_sides'])):
                    answer += ' Promień się nie zmienił.'
        return dict(status='geometry_followup', answer_language='pl', answer=answer,
                    geometry_intent='incircle_comparison')
    if re.fullmatch(r'(?:jak zmienił się środek ciężkości(?: po korekcie)?|porównaj środek ciężkości przed i po korekcie|o ile przesunął się środek ciężkości)', q):
        previous = state.get('previous_triangle')
        if previous is None:
            answer = 'Najpierw popraw współrzędne wierzchołka, żebym mógł porównać środki ciężkości.'
        else:
            before = previous['centroid']
            after = state['triangle']['centroid']
            if before is None or after is None:
                answer = 'Porównanie wymaga dwóch trójkątów. Przy współliniowych lub pokrywających się punktach środek ciężkości trójkąta jest nieokreślony.'
            else:
                dx, dy = (Fraction(new)-Fraction(old) for old,new in zip(before,after))
                answer = (f"Środek ciężkości przed korektą ({', '.join(before)}), po korekcie ({', '.join(after)}). "
                          f'Przesunięcie (Δx, Δy) = ({dx}, {dy}). '
                          'Środek ciężkości jest średnią współrzędnych trzech wierzchołków, więc przesuwa się o jedną trzecią zmiany jednego wierzchołka.')
        return dict(status='geometry_followup', answer_language='pl', answer=answer,
                    geometry_intent='centroid_comparison')
    comparison = re.fullmatch(
        r'(?:jak zmieniła się wysokość|porównaj wysokość|o ile zmieniła się wysokość)'
        r'(?: do (?:boku )?(ab|bc|ca|ac|ba|cb))?(?: przed i po korekcie| po korekcie)?', q)
    continuation = (re.fullmatch(r'(?:do (?:boku )?)?(ab|bc|ca|ac|ba|cb)', q)
                    if state.get('awaiting_comparison_side') else None)
    if comparison or continuation:
        previous = state.get('previous_triangle')
        current = state['triangle']
        side = (comparison or continuation)[1]
        state.pop('awaiting_side', None)
        state.pop('awaiting_comparison_side', None)
        if previous is None:
            answer = 'Najpierw popraw współrzędne wierzchołka, żebym mógł porównać wysokość.'
        elif not previous['heights'] or not current['heights']:
            answer = 'Porównanie wysokości wymaga dwóch trójkątów. Przed korektą lub po niej punkty nie tworzą trójkąta.'
        elif not side:
            state['awaiting_comparison_side'] = True
            answer = 'Do którego boku porównać wysokość? Wybierz AB, BC lub CA.'
        else:
            from math import sqrt

            label = {'AB':'AB','BC':'BC','AC':'CA'}[''.join(sorted(side.upper()))]
            before, after = previous['heights'][label], current['heights'][label]
            index = ('AB','BC','CA').index(label)
            old_twice_area = 2*Fraction(previous['area'])
            new_twice_area = 2*Fraction(current['area'])
            old_square, new_square = (triangle['squared_sides'][index] for triangle in (previous,current))
            change = new_twice_area**2*old_square-old_twice_area**2*new_square
            answer = f'Wysokość do boku {label} przed korektą wynosiła {before}, po korekcie wynosi {after}. '
            if not change:
                answer += 'Wysokość się nie zmieniła.'
            else:
                direction = 'wzrosła' if change > 0 else 'zmalała'
                if '√' not in before+after:
                    difference = str(abs(Fraction(after)-Fraction(before)))
                else:
                    # Rationalize the difference of the squares to avoid subtraction of nearly equal heights.
                    total = float(new_twice_area)/sqrt(new_square)+float(old_twice_area)/sqrt(old_square)
                    difference = f'około {float(abs(change)/(old_square*new_square))/total:.6g}'
                answer += f'Wysokość {direction} o {difference}.'
        app.store.state(session,STATE,state)
        return dict(status='geometry_followup',answer_language='pl',answer=answer,geometry_intent='altitude_comparison')
    if q in ('podsumuj korektę', 'co zmieniło się w trójkącie po korekcie'):
        previous = state.get('previous_triangle')
        if previous is None:
            answer = 'Najpierw popraw współrzędne wierzchołka, żebym mógł podsumować korektę.'
        else:
            current = state['triangle']
            before, after = (Fraction(t['area']) for t in (previous, current))
            lines = [f'Pole {before} → {after} (zmiana {after-before}).']
            if 'zdegenerowany' in (previous['kind'], current['kind']):
                for name, triangle in (('Przed korektą', previous), ('Po korekcie', current)):
                    lines.append(f"{name} punkty nie tworzą trójkąta." if triangle['kind']=='zdegenerowany'
                                 else f"{name} trójkąt jest {triangle['kind']}, obwód {triangle['perimeter']}.")
            else:
                lines.extend([f"Typ według kątów: {previous['kind']} → {current['kind']}.",
                              f"Obwód {previous['perimeter']} → {current['perimeter']}."])
                for label, key in (('Środek ciężkości', 'centroid'), ('Ortocentrum', 'orthocenter')):
                    old, new = previous[key], current[key]
                    lines.append(f"{label} ({', '.join(old)}) → ({', '.join(new)}).")
            answer = '\n'.join(lines)
        return dict(status='geometry_followup', answer_language='pl', answer=answer,
                    geometry_intent='correction_summary')
    if re.fullmatch(r'(?:jak zmieniły się kąty(?: po korekcie)?|porównaj kąty przed i po korekcie)', q):
        from math import atan2, degrees

        previous = state.get('previous_triangle')
        current = state['triangle']
        if previous is None:
            answer = 'Najpierw popraw współrzędne wierzchołka, żebym mógł porównać kąty.'
        elif 'zdegenerowany' in (previous['kind'], current['kind']):
            answer = 'Porównanie kątów wymaga dwóch trójkątów. Przed korektą lub po niej punkty nie tworzą trójkąta.'
        else:
            def angles(triangle):
                vertices = triangle['vertices']
                result = []
                for i, (x,y) in enumerate(vertices):
                    (a,b), (c,d) = vertices[(i+1)%3], vertices[(i+2)%3]
                    u,v = a-x,b-y
                    w,z = c-x,d-y
                    result.append(degrees(atan2(abs(u*z-v*w),u*w+v*z)))
                return result

            lines = []
            for label, before, after in zip('ABC', angles(previous), angles(current)):
                delta = after-before
                change = f'{delta:+.4f}°' if abs(delta) >= .00005 else '0° w podanej dokładności'
                lines.append(f'Kąt {label}: {before:.4f}° → {after:.4f}° (zmiana {change}).')
            lines.append(f"Typ według kątów: {previous['kind']} → {current['kind']}.")
            answer = '\n'.join(lines)
        return dict(status='geometry_followup',answer_language='pl',answer=answer,geometry_intent='angle_comparison')
    if q in ('czy trójkąty są podobne', 'sprawdź podobieństwo przed i po korekcie'):
        previous = state.get('previous_triangle')
        current = state['triangle']
        if previous is None:
            answer = 'Najpierw popraw współrzędne wierzchołka, żebym mógł sprawdzić podobieństwo.'
        elif 'zdegenerowany' in (previous['kind'], current['kind']):
            answer = 'Sprawdzenie podobieństwa wymaga dwóch trójkątów. Przed korektą lub po niej punkty nie tworzą trójkąta.'
        else:
            from math import isqrt

            ratios = [Fraction(new, old) for old, new in
                      zip(previous['squared_sides'], current['squared_sides'])]
            answer = ('Porównuję kwadraty długości odpowiadających boków po korekcie i przed nią. '
                      + ', '.join(f'{side}: {ratio}' for side, ratio in zip(('AB', 'BC', 'CA'), ratios)) + '. ')
            if len(set(ratios)) == 1:
                squared_scale = ratios[0]
                numerator = isqrt(squared_scale.numerator)
                denominator = isqrt(squared_scale.denominator)
                scale = (str(Fraction(numerator, denominator))
                         if numerator**2 == squared_scale.numerator and denominator**2 == squared_scale.denominator
                         else f'√({squared_scale})')
                answer += (f'Trójkąty są podobne w kolejności A–B–C. Skala wynosi {scale}, '
                           f'a stosunek pól po korekcie i przed nią wynosi {squared_scale}.')
            else:
                answer += 'Boki nie są proporcjonalne w kolejności A–B–C.'
        return dict(status='geometry_followup', answer_language='pl', answer=answer,
                    geometry_intent='similarity_comparison')
    correction=re.fullmatch(r'(?:popraw|zmień)\s+(?:wierzchołek\s+)?([abc])\s+(?:na\s*)?\(\s*(-?[0-9]{1,5})\s*,\s*(-?[0-9]{1,5})\s*\)',q)
    if correction and state['triangle'].get('vertices'):
        from integrated_math.mathematics_reference import triangle_coordinates

        vertices=[point[:] for point in state['triangle']['vertices']]
        label,x,y=correction.groups()
        vertices['abc'.index(label)]=[int(x),int(y)]
        command='Przeanalizuj trójkąt '+', '.join(
            f'{name}({px},{py})' for name,(px,py) in zip('ABC',vertices))
        result=triangle_coordinates(command)
        app.store.state(session,STATE,dict(profile=data['_memory_profile'],triangle=result['triangle'],previous_triangle=state['triangle']))
        result['answer']=f'Poprawiony wierzchołek {label.upper()} = ({x}, {y}).\n'+result['answer']
        return result
    if q in ('dlaczego te okręgi są styczne', 'wyjaśnij twierdzenie feuerbacha', 'dlaczego okrąg dziewięciu punktów jest styczny do wpisanego'):
        evidence = state['triangle'].get('feuerbach')
        if not evidence:
            answer = ('Punkty nie tworzą trójkąta, więc nie ma tych okręgów.' if state['triangle']['kind']=='zdegenerowany'
                      else 'Przeanalizuj trójkąt ponownie, żebym mógł sprawdzić oba okręgi.')
        elif evidence['relation']=='internally_tangent':
            answer = (f"Kwadrat odległości środków NI² = {evidence['distance_squared']}. "
                      f"Kwadrat różnicy promieni (R/2 − r)² = {evidence['expected']}. "
                      "Odległość środków jest równa różnicy promieni, więc okręgi są styczne wewnętrznie.")
        elif evidence['relation']=='coincident':
            answer = 'Środki i promienie są takie same, więc okręgi się pokrywają.'
        else:
            answer = 'Rachunek nie potwierdził styczności tych okręgów.'
        return dict(status='geometry_followup',answer_language='pl',answer=answer,geometry_intent='feuerbach_justification')
    if re.match(r'^(?:dlaczego|wyjaśnij,? dlaczego|skąd wiadomo)\b',q):
        triangle = state['triangle']
        if re.search(r'\bpole\b',q):
            vertices = triangle.get('vertices')
            if not vertices:
                answer = 'Podaj współrzędne trzech wierzchołków. Potrzebuję ich, żeby pokazać obliczenie pola.'
            else:
                (ax,ay),(bx,by),(cx,cy) = vertices
                ux,uy,vx,vy = bx-ax,by-ay,cx-ax,cy-ay
                determinant = ux*vy-uy*vx
                answer = (f'Wektory AB = ({ux}, {uy}) i AC = ({vx}, {vy}) dają wyznacznik '
                          f'{ux}·({vy}) − ({uy})·({vx}) = {determinant}. '
                          f'Pole to połowa jego wartości bezwzględnej, czyli {triangle["area"]}.')
                claim = re.search(r'\bpole\s+wynosi\s+(zero|[-−]?\d{1,12}(?:[.,]\d{1,12}|/[1-9]\d{0,11})?)(?![\w/.,])', q)
                if claim:
                    raw = claim[1]
                    claimed = Fraction(0) if raw == 'zero' else Fraction(raw.replace('−','-').replace(',','.'))
                    actual = Fraction(triangle['area'])
                    if claimed != actual:
                        answer = f'W pytaniu podano pole {claimed}. Z tych współrzędnych wynika pole {actual}. ' + answer
                if not determinant:
                    answer += ' Zerowy wyznacznik oznacza, że punkty są współliniowe.'
        elif re.search(r'prostokątn|ostrokątn|rozwartokątn|typ trójkąta',q):
            kind = triangle['kind']
            if kind == 'zdegenerowany':
                answer = 'Punkty są współliniowe lub się pokrywają, więc typ trójkąta według kątów jest nieokreślony.'
            else:
                a,b,c = sorted(triangle['squared_sides'])
                relation = '=' if a+b==c else '>' if a+b>c else '<'
                answer = f'Kwadraty boków spełniają {a} + {b} {relation} {c}. Z porównania wynika, że trójkąt jest {kind}.'
                claimed_kind = re.search(r'\btrójkąt jest (prostokątny|ostrokątny|rozwartokątny)\b',q)
                if claimed_kind and claimed_kind[1] != kind:
                    answer = f'W pytaniu założono, że trójkąt jest {claimed_kind[1]}. Z długości boków wynika, że jest {kind}. ' + answer
        else:
            return None
        return dict(status='geometry_followup',answer_language='pl',answer=answer,geometry_intent='justification')
    path=app.root/'data/geometry-intent-086.json'
    if not path.is_file():
        return None
    side=re.search(r'\b(ab|bc|ca|ac|ba|cb)\b',q)
    if state.get('awaiting_side') and side and re.fullmatch(r'(?:do (?:boku )?)?(?:ab|bc|ca|ac|ba|cb)',q):
        intent='altitude'
    elif len(q)<=160 and re.match(r'^(?:gdzie|ile|jak(?:a|i|ą|ie)?|w jakim|podaj|oblicz|wyznacz|znajdź)\b',q):
        model=load(path)
        features={word[:5] for word in re.findall(r'\w+',q) if len(word)>=4}
        active=[model['vocab'][word] for word in features if word in model['vocab']]
        if not active:
            return None
        scores=[bias+sum(model['weights'][i][j] for i in active) for j,bias in enumerate(model['bias'])]
        intent=model['labels'][max(range(len(scores)),key=scores.__getitem__)]
        anchors={'area':r'\bpole\b|powierzchni', 'altitude':r'wysokoś', 'centroid':r'środkow|środ(?:ek|ka) ciężkości', 'orthocenter':r'ortocentr|wysokoś'}
        if not re.search(anchors[intent],q):
            return None
        if re.search(r'wysokoś',q):
            intersection=re.search(r'przeci|spotyk|zbieg|schodz|wspólny punkt',q)
            length=re.search(r'długoś|dług|mierzy|do boku|do podstawy',q)
            if intersection and length or not intersection and not length and intent=='orthocenter':
                return dict(status='geometry_followup',answer_language='pl',answer='Pytasz o długość wysokości czy o punkt przecięcia wysokości?')
            if intersection:
                intent='orthocenter'
            elif length:
                intent='altitude'
    else:
        return None

    triangle=state['triangle']
    state.pop('awaiting_comparison_side', None)
    state['awaiting_side']=False
    if intent=='area':
        answer=f"Pole tego trójkąta wynosi {triangle['area']}."
    elif triangle['kind']=='zdegenerowany':
        answer='Punkty nie tworzą trójkąta, więc ta własność nie jest określona.'
    elif intent=='altitude' and not side:
        state['awaiting_side']=True
        answer='Do którego boku mam podać wysokość? Wybierz AB, BC lub CA.'
    elif intent=='altitude':
        label={'AB':'AB','BC':'BC','AC':'CA'}[''.join(sorted(side[1].upper()))]
        answer=f"Wysokość do boku {label} wynosi {triangle['heights'][label]}."
    else:
        key,name=('centroid','Środek ciężkości') if intent=='centroid' else ('orthocenter','Ortocentrum')
        answer=f"{name} leży w punkcie ({', '.join(triangle[key])})."
    app.store.state(session,STATE,state)
    return dict(status='geometry_followup',answer_language='pl',answer=answer,geometry_intent=intent)










