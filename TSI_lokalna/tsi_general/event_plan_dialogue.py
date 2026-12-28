"""Keep event details supplied by the user within the current conversation."""
import re

KEY = 'event_plan_v1'
PERSON = r'[A-ZĄĆĘŁŃÓŚŹŻ][a-ząćęłńóśźż-]+'
ACTION = r'przyniesie|ma przynieść|przygotuje'

def reply(app, text, data, session):
    if data.get('mode','auto') != 'auto' or data.get('use_material') or data.get('response_language') == 'en':
        return None
    state = app.store.state(session, KEY) or {}
    profile = data['_memory_profile']
    if state.get('profile') != profile:
        state = {}
    opening = re.match(r'(.{1,60}?) organizujemy ([^.?!]+)\.', text)
    if opening:
        state = dict(profile=profile, when=opening[1], event=opening[2], tasks={})
    if not state:
        return None
    if opening or re.match(r'(?:Mała zmiana|Zmiana|Korekta):', text, re.I):
        for part in re.split(r'[.,]|\s+a\s+',text):
            part = part.strip().split(':')[-1].strip()
            direct = re.fullmatch(rf'({PERSON}) ({ACTION}) (.+)',part)
            inverse = re.fullmatch(rf'(.+) przygotuje ({PERSON})',part)
            if direct:
                person, action, item = direct.groups()
                verb = 'przygotuje' if action == 'przygotuje' else 'przyniesie'
            elif inverse:
                item, person = inverse.groups()
                verb = 'przygotuje'
            else:
                continue
            key = (verb, item.casefold().split()[0])
            tasks = state['tasks']
            encoded = ':'.join(key)
            previous = tasks.get(encoded)
            if previous:
                item = previous[2]
            tasks[encoded] = [person, verb, item]
        rain = re.search(r'Jeśli będzie padać, przeniesiemy się (do [^.?!]+)',text,re.I)
        if rain:
            state['rain_place'] = rain[1]
        app.store.state(session,KEY,state)
        answer = 'Uwzględniłem zmianę w planie.' if not opening else f'Zapisałem plan: {state["when"].lower()} organizujemy {state["event"]}.'
    else:
        weather = bool(re.match(r'Pada\b', text, re.I))
        summary = bool(re.search(r'gdzie się spotkamy|kto za co odpowiada',text,re.I))
        draft = bool(re.match(r'Napisz z tego .+wiadomość',text,re.I))
        if not (weather or summary or draft):
            return None
        if weather:
            state['raining'] = True
            app.store.state(session,KEY,state)
        place = state.get('rain_place')
        if place and state.get('raining'):
            location = f'Ze względu na deszcz przenosimy spotkanie {place}.'
        elif place:
            location = f'W razie deszczu przeniesiemy spotkanie {place}.'
        else:
            location = 'Miejsce spotkania jest jeszcze do ustalenia.'
        tasks = ' '.join(f'{person} {verb} {item}.' for person,verb,item in state['tasks'].values())
        answer = f'{location} {tasks}'.strip()
        if draft:
            answer = f'Cześć! {state["when"]} organizujemy {state["event"]}. {answer}'
            if re.search(r'nie ustaliliśmy jeszcze godziny',text,re.I):
                answer += ' Godzinę podamy później.'
    return dict(status='conversation_result',answer_language='pl',answer=answer)
