"""Read and update user-stated plans before external lookup."""
import re
from threading import RLock

from dialogue_service import fold

KEY = 'working_conversation_v1'
LOCK = RLock()
MOVE = r'(?:idę|ide|jadę|jade|wybieram się|wybieram sie|I (?:am going|go)|I’m going|I\x27m going)'
WHEN = r'(?:dziś|dzis|dzisiaj|jutro|pojutrze|today|tomorrow|(?:w|we|on)\s+(?:poniedziałek|wtorek|środę|czwartek|piątek|sobotę|niedzielę|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday))'
PLACE = r'(?:do|na|to)\s+[^,;.?!]{1,80}?'
PERSON = r'[^\W\d_]+(?:[- ][^\W\d_]+){0,2}?'
PLAN = re.compile(
    rf'(?:(?P<before>{WHEN})\s+)?(?:(?P<move>{MOVE})\s+)?'
    rf'(?P<place>{PLACE})(?:\s+(?:z|ze|with)\s+(?P<person>{PERSON}))?'
    rf'(?:\s+(?P<after>{WHEN}))?', re.I)
CORRECTION = re.compile(r'^(?:jednak|poprawka|sprostowanie|actually|correction)\b[:,]?\s*', re.I)
QUESTIONS = (
    ('person', r'(?:z kim (?:tam )?(?:ide|jade)|who am i going with|who is going with me)'),
    ('when', r'(?:kiedy (?:ide|jade)|when am i going(?: to)?)'),
    ('place', r'(?:dokad (?:ide|jade)|co robie|where am i going|what am i doing)'),
)


def reply(answer, language, action, records=(), missing=None):
    result = dict(status='needs_clarification' if missing else 'conversation_result',
                  answer=answer, answer_language=language,
                  conversation_memory=dict(action=action, source='user_turns', records=list(records)),
                  memory_context_question=True)
    if missing:
        result['missing'] = [missing]
    else:
        result['output_verified'] = True
    return result


def parse_plans(text, allow_ellipsis=False):
    clauses = re.split(r'(?:[,;]\s*(?:a\s+|and\s+)?|\s+(?:a|and)\s+(?=' + WHEN + r'\b))', text, flags=re.I)
    plans = []
    for clause in clauses:
        clause = clause.strip()
        inverted = re.fullmatch(rf'({PLACE})\s+({MOVE})(\s+.+)?',clause,re.I)
        if inverted:
            clause = inverted[2]+' '+inverted[1]+(inverted[3] or '')
        match = PLAN.fullmatch(clause)
        if not match or not (match['move'] or plans or allow_ellipsis and match['person']):
            return []
        place = match['place']
        if not re.fullmatch(r'(?:do|na|to)(?:\s+[^\W\d_]+){1,5}', place, re.I):
            return []
        if re.search(r'\b(?:z|ze|with|i|and)\b',fold(place)):
            return []
        if re.search(r'\b(?:nie|chyba|moze|not|maybe|might|jesli|if)\b', fold(clause)):
            return []
        plans.append(dict(place=place, person=match['person'], when=match['before'] or match['after']))
    return plans


def place_key(place):
    return re.sub(r'^(?:do|na|to)\s+', '', fold(place))


def plan_key(row):
    return [place_key(row['place']), fold(row['when'] or '')]


def select_plans(records, focus, field, clue):
    if not clue or clue=='tam':
        focused = [row for row in records if plan_key(row)==focus]
        if len(focused)==1:
            return focused, 'focus'
        return records, 'session'
    when = re.search(r'(?:^|\s)('+fold(WHEN)+r')$', clue, re.I)
    day = when[1] if when else ''
    place = clue[:when.start()].strip() if when else clue
    # Explicit references can point past the current focus. Check for conflicts
    # across both windows before treating a hit as unique.
    def matches(row):
        key = plan_key(row)
        return (not place or field!='place' and key[0]==place_key(place)) and (not day or key[1]==day)

    recent = [row for row in records[-5:] if matches(row)]
    older = [row for row in records[:-5] if matches(row)]
    return recent+older, 'earlier_session' if older else 'recent'


def learned_question(text, records):
    if not records or not re.match(r'^(?:kto|z kim|czyja|czy wiesz|gdzie|dokad|kiedy|na kiedy|ktorego|w jakim|w ktorym|w jakie|co|jaki)\b',text):
        return None
    anchors = {place_key(row['place']) for row in records
               if re.search(r'\b'+re.escape(place_key(row['place']))+r'\b',text)}
    days = set(re.findall(r'\b(?:'+fold(WHEN)+r')\b',text,re.I))
    if len(anchors)>1 or len(days)>1 or not (anchors or days):
        return None
    from dialogue_intent import predict
    label,margin = predict(text)
    if not label.startswith('plan_') or margin<0.75:
        return None
    field=label[5:]
    if field=='place' and not days:
        return None
    clue=' '.join(part for part in (next(iter(anchors),''),next(iter(days),'')) if part)
    return field,clue,round(margin,3)


def route(app, text, data, session):
    if len(text)>500 or data.get('use_material') or data.get('files') or data.get('paths'):
        return None
    language = data.get('response_language') or 'pl'
    en = language == 'en'
    raw = text.strip()
    change = CORRECTION.match(raw)
    statement = raw[change.end():] if change else raw
    statement, _, question = statement.partition('. ')
    if '?' in statement:
        plans = []
        query = raw
    else:
        plans = parse_plans(statement.rstrip('.! '), allow_ellipsis=bool(change))
        query = question or raw
    folded_query = fold(query).strip(' .?!')
    folded_query = re.sub(r'^(?:a|and)\s+', '', folded_query)
    match = None
    for field, pattern in QUESTIONS:
        match = re.fullmatch(pattern + r'(?:\s+(.+))?', folded_query)
        if match:
            if field=='place' and match[1] and not re.fullmatch(fold(WHEN),match[1],re.I):
                match = None
            break
    if plans and not change and question and not match:
        return None
    if change and not plans:
        return None
    with LOCK:
        memory = app.store.state(session, KEY) or {}
        previous = memory.get('plans', [])
        focus = memory.get('focus')
        learned = None
        if not plans and not match:
            learned = learned_question(folded_query,previous)
            if learned is None:
                return None
        if not previous and not plans:
            source = app.dialogue.state(session) or {}
            if source.get('source_text') or source.get('text'):
                return None
        if change:
            if len(plans) != 1:
                return reply('Wskaż jeden plan do poprawy.' if not en else 'Specify one plan to correct.',
                             language, 'clarify', missing='one_plan')
            new = plans[0]
            candidates = [i for i, old in enumerate(previous) if place_key(old['place']) == place_key(new['place'])]
            if len(candidates)>1 and new['when']:
                candidates = [i for i in candidates if fold(previous[i]['when'] or '')==fold(new['when'])]
            if len(candidates) != 1:
                return reply('Wskaż, którego zapisanego planu dotyczy poprawka.' if not en else 'Which saved plan should I update?',
                             language, 'clarify', missing='plan_to_correct')
            index = candidates[0]
            old = previous[index]
            updated = {key: new[key] or value for key, value in old.items()}
            records = [*previous]
            records[index] = updated
            focus = plan_key(updated)
            app.store.state(session, KEY, dict(plans=records,focus=focus))
            if not match:
                details = []
                for key, label in [('person','Companion' if en else 'Osoba'),('when','Time' if en else 'Czas')]:
                    if updated[key] != old[key]:
                        details.append(f"{label}: {old[key] or '—'} → {updated[key]}.")
                return reply(('Updated the plan ' if en else 'Zaktualizowałem plan ')+updated['place']+'. '+ ' '.join(details),
                             language, 'update', [updated])
        elif plans:
            records = list(previous)
            for plan in plans:
                if plan not in records:
                    records.append(plan)
            records = records[-60:]
            focus = plan_key(plans[0]) if len(plans)==1 else None
            app.store.state(session, KEY, dict(plans=records,focus=focus))
            if not match:
                return reply(f'Zapisałem w tej rozmowie: {len(plans)}.' if not en else f'Plans recorded in this conversation: {len(plans)}.',
                             language, 'write', plans)
        else:
            records = previous
        if learned:
            field,clue,margin=learned
        else:
            clue=match[1]
        matched, layer = select_plans(records,focus,field,clue)
        values = {row[field] for row in matched}
        if len(values) != 1 or None in values:
            return reply('Doprecyzuj, którego planu dotyczy pytanie, albo podaj brakujące dane.' if not en else
                         'Specify which plan you mean or provide the missing information.',
                         language, 'clarify', missing='conversation_plan')
        value = next(iter(values))
        if field=='person':
            value = ('With ' if en else 'Z ')+value
        if len(matched)==1:
            app.store.state(session, KEY, dict(plans=records,focus=plan_key(matched[0])))
        result = reply(value[0].upper()+value[1:]+'.', language, 'read', matched)
        result['conversation_memory']['layer'] = layer
        if learned:
            result['conversation_memory']['learned_intent'] = dict(field=field,margin=margin)
        return result

