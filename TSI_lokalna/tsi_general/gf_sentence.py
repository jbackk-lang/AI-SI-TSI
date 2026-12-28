"""Turn a supported TSI sentence plan into a GF tree and linearize it."""
import json
import re
import subprocess
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

NOUNS={'pies':'Dog','kot':'Cat','książka':'Book','dom':'House','ogród':'Garden','wiewiórka':'Squirrel','las':'Forest'}
QUALITIES={'mały':'Small','duży':'Big','stary':'Old','rudy':'Ginger'}
COUNTS={'sg':'Single','pl':'Many'}
MOTION={'spać':'Sleep','zasnąć':'FallAsleep'}
ACTIONS={'zobaczyć':'See','czytać':'Read','przeczytać':'ReadThrough','szukać':'Seek',
         'znaleźć':'Find','rozmawiać':'TalkWith'}
STATE_KEY='gf_sentence_context_v1'
JOINS = {'i': 'JoinAnd', 'lub': 'JoinOr', 'ale': 'JoinBut', 'bo': 'JoinBecause', 'więc': 'JoinTherefore'}
JOIN_PREFIXES = tuple(name + ' ' for name in JOINS.values())
STATEMENT_TREE = (
    r'(?:Event|ActOn|Timed(?:Event(?:At)?|Action) (?:NowPresent|TodayPast|TodayPresent))'
    r' (?:Yes|No) [A-Za-z() ]+'
)
ENTITY_TREE=r'(?:Thing|Describe) (?:Single|Many|Two) [A-Za-z ]+'

class PlanError(ValueError):
    pass


def fields(value,allowed,required):
    if not isinstance(value,dict) or value.keys()-allowed or required-value.keys():
        raise PlanError('Plan ma brakujące lub nieobsługiwane pola.')
    return value


def symbol(table,value):
    if not isinstance(value,str) or value not in table:
        raise PlanError('Ta forma słownikowa lub wartość nie jest jeszcze dostępna w gramatyce GF.')
    return table[value]


@lru_cache(maxsize=4)
def lexicon(folder):
    shared=json.loads((folder/'gf-tsi-lexicon.json').read_text(encoding='utf8'))
    nouns=NOUNS|{lemma:entry['symbol'] for lemma,entry in shared['nouns'].items()}
    qualities=QUALITIES|{lemma:entry['symbol'] for lemma,entry in shared['adjectives'].items()}
    return nouns,qualities


def entity(raw,nouns,qualities):
    value={'rzeczownik':raw} if isinstance(raw,str) else fields(raw,{'rzeczownik','przymiotnik','liczba'},{'rzeczownik'})
    count=symbol(COUNTS | {'2':'Two'},value.get('liczba','sg'))
    noun=symbol(nouns,value['rzeczownik'])
    if 'przymiotnik' in value:
        return f'(Describe {count} {symbol(qualities,value["przymiotnik"])} {noun})'
    return f'(Thing {count} {noun})'


def time_plan(value, verb):
    time = fields(value, {'czas', 'określenie', 'odniesienie'}, {'czas', 'określenie'})
    tense, marker = time['czas'], time['określenie']
    reference = time.get('odniesienie', 'wypowiedź')
    if tense not in ('przeszły', 'teraźniejszy') or marker not in ('teraz', 'dziś'):
        raise PlanError('Wybierz czas przeszły lub teraźniejszy i określenie „teraz” albo „dziś”.')
    if reference == 'narracja' and marker == 'teraz' and tense == 'przeszły':
        return 'NarrativeNowPast'
    if reference != 'wypowiedź':
        raise PlanError('Punkt odniesienia „narracja” jest dostępny dla „teraz” w czasie przeszłym.')
    if marker == 'teraz' and tense == 'przeszły':
        raise PlanError('Jeśli „teraz” oznacza chwilę wypowiedzi, wybierz czas teraźniejszy. Dla „teraz” w opowieści wskaż odniesienie „narracja”.')
    if tense == 'teraźniejszy' and verb in ('zasnąć', 'zobaczyć', 'przeczytać', 'znaleźć'):
        raise PlanError('Ten czasownik jest dokonany. Do opisu czynności trwającej wybierz formę niedokonaną.')
    if marker == 'teraz':
        return 'NowPresent'
    return 'TodayPast' if tense == 'przeszły' else 'TodayPresent'


def tree(plan,nouns,qualities):
    p=fields(plan,{'podmiot','czasownik','miejsce','dopełnienie','negacja','czas'},{'podmiot','czasownik'})
    negative=p.get('negacja',False)
    if not isinstance(negative,bool):
        raise PlanError('Negacja ma wartość true albo false.')
    polarity='No' if negative else 'Yes'
    actor=entity(p['podmiot'],nouns,qualities)
    verb = p['czasownik']
    clock = time_plan(p['czas'], verb) if 'czas' in p else None
    if isinstance(verb, str) and verb in MOTION and 'dopełnienie' not in p:
        if 'miejsce' in p:
            place = fields(p['miejsce'], {'przyimek', 'fraza'}, {'przyimek', 'fraza'})
            if place['przyimek'] != 'w':
                raise PlanError('W tej gramatyce miejsce jest określane przyimkiem „w”.')
            prefix = f'TimedEventAt {clock}' if clock else 'Event'
            location = entity(place['fraza'], nouns, qualities)
            return f'{prefix} {polarity} {actor} {MOTION[verb]} (Inside {location})'
        if clock:
            return f'TimedEvent {clock} {polarity} {actor} {MOTION[verb]}'
    if isinstance(verb, str) and verb in ACTIONS and 'dopełnienie' in p and 'miejsce' not in p:
        prefix = f'TimedAction {clock}' if clock else 'ActOn'
        object_tree = entity(p['dopełnienie'], nouns, qualities)
        return f'{prefix} {polarity} {actor} {ACTIONS[verb]} {object_tree}'
    raise PlanError('Sprawdź czasownik i wymagane pola miejsca lub dopełnienia.')


def gf(command,folder):
    result=subprocess.run([str(folder/'gf.exe'),'--run',str(folder/'TSIJoined.pgf')],
                          input=command+'\nq\n',capture_output=True,
                          encoding='utf8',text=True,timeout=12,
                          creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),check=True)
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def linearize(expression,folder):
    lines=gf(f'l -bind -lang=TSIJoinedPol {expression}',folder)
    if len(lines)!=1 or not re.fullmatch(r"[^\W\d_]+(?:(?:[ -]|, )[^\W\d_]+)*",lines[0]):
        raise PlanError('GF nie zwrócił jednego zdania dla tego planu.')
    return lines[0][0].upper()+lines[0][1:]+'.'


def parse(text,folder,category,pattern):
    sentence=text.strip().rstrip('.').strip()
    if len(sentence)>180 or not re.fullmatch(r"[^\W\d_]+(?:[ -][^\W\d_]+)*",sentence):
        raise PlanError('Podaj jedno zdanie do przekształcenia.')
    sentence=sentence[0].lower()+sentence[1:]
    analyses=gf(f'p -lang=TSIJoinedPol -cat={category} '+json.dumps(sentence,ensure_ascii=False),folder)
    trees=set(line for line in analyses if re.fullmatch(pattern,line))
    if len(trees)!=1:
        raise PlanError('GF nie rozpoznał jednego planu tego zdania w obecnej gramatyce.')
    return next(iter(trees))


def parse_statement(text, folder, pattern=STATEMENT_TREE):
    try:
        return parse(text, folder, 'Statement', pattern)
    except PlanError:
        # GF places the location before the verb. Normalize the two supported orders.
        parts = re.fullmatch(
            r'\s*(.+?)\s+(?:(dziś|teraz)\s+)?((?:nie\s+)?(?:zasn|spa|śpi)[^\W\d_]*)'
            r'\s+(w\s+[^.!?]+)[.]?\s*', text, re.I
        )
        if not parts:
            raise
        ordered = ' '.join(part for part in (parts[1], parts[4], parts[2], parts[3]) if part)
        return parse(ordered, folder, 'Statement', pattern)


def parse_temporal_clause(sentence, folder):
    try:
        return parse_statement(sentence, folder)
    except PlanError as error:
        if not re.search(r'\bteraz\b', sentence, re.I):
            raise
        try:
            parse_statement(
                sentence, folder,
                r'Timed(?:Event(?:At)?|Action) NarrativeNowPast (?:Yes|No) [A-Za-z() ]+'
            )
        except PlanError:
            raise error
        time_plan({'czas': 'przeszły', 'określenie': 'teraz'}, None)


def parse_temporal_request(sentence, folder):
    clauses = re.split(r'(?:\s*,\s*|\s+)(i|lub|ale|bo|więc)\s+', sentence, flags=re.I)
    if len(clauses) == 1:
        return parse_temporal_clause(sentence, folder)
    if len(clauses) != 3:
        raise PlanError('Podaj dwie części zdania połączone przez „i”, „lub”, „ale”, „bo” lub „więc”.')
    left, conjunction, right = clauses
    trees = []
    for index, clause in enumerate((left, right), 1):
        try:
            trees.append(parse_temporal_clause(clause, folder))
        except PlanError as error:
            raise PlanError(f'Część {index}. {error}') from error
    join = JOINS[conjunction.casefold()]
    if join == 'JoinBecause':
        trees.reverse()  # Both causal constructors take the cause first.
    return f'{join} ({trees[0]}) ({trees[1]})'


def edit(original,operation):
    if operation in ('Single','Many','Two'):
        expression=re.sub(r'^((?:Event|ActOn|Timed(?:Event(?:At)?|Action) [A-Za-z]+) (?:Yes|No) \((?:Thing|Describe) )(?:Single|Many|Two)\b',
                          lambda match:match[1]+operation,original,count=1)
    else:
        expression=re.sub(r'^((?:Event|ActOn|Timed(?:Event(?:At)?|Action) [A-Za-z]+) )(?:Yes|No)\b',lambda match:match[1]+operation,original,count=1)
    return expression


def suggestion(text,previous):
    split=re.fullmatch(r'\s*(.+?[.])\s+((?:jak|co)\s+.+)\s*',text,re.I)
    if split and re.search(r'\b(?:zabrzmi|powiedzieć|napisać|będzie)\b',split[2],re.I):
        if re.search(r'\b(?:liczbę mnogą|liczbie mnogiej|było kilka|było więcej)\b',split[2],re.I):
            return split[1],'Many',None
        if re.search(r'\b(?:liczbę pojedynczą|liczbie pojedynczej)\b',split[2],re.I):
            return split[1],'Single',None
    if previous:
        if re.fullmatch(r'\s*(?:a\s+)?teraz\s+zaprzecz[.!? ]*',text,re.I):
            return None,'No',None
        if re.fullmatch(r'\s*(?:a\s+)?gdyby\s+by(?:ły|ly|ło|lo)\s+(?:dwie|dwa|2)[?.! ]*',text,re.I):
            return None,'Two',None
        location=re.fullmatch(r'\s*(?:jednak|a jednak)\s+(w\s+[^.!?]+)[.!? ]*',text,re.I)
        if location and previous.startswith('Event '):
            return None,'place',location[1]
        negation=re.fullmatch(r'\s*(?:a\s+)?teraz\s+powiedz,\s*że\s+(?:(?:jej|go|ich)\s+)?nie\s+(zobacz\w*|spa\w*)[.! ]*',text,re.I)
        if negation and previous.startswith('ActOn ')==negation[1].casefold().startswith('zobacz'):
            return None,'No',None
        replacement=re.fullmatch(r'\s*(?:dobrze,\s*)?(?:a\s+)?gdyby\s+zamiast\s+([^\W\d_]+)\s+by(?:ł|l)(?:y|i|a|o)?\s+([^.!?]+)[.!? ]*',text,re.I)
        if replacement:
            return None,'subject',replacement.groups()
    return None


def replace_subject(app,original,reference,replacement,folder):
    match=re.match(r'^((?:Event|ActOn) (?:Yes|No) )\((?:Thing|Describe) (?:Single|Many|Two) (?:[A-Za-z]+ )?([A-Za-z]+)\)',original)
    if not match:
        raise PlanError('Wskaż podmiot, który mam zmienić.')
    if not hasattr(app,'_gf_morphology'):
        from polish_matrices import PolishMatrices
        app._gf_morphology=PolishMatrices(app.root)
    lemmas={row['lemma'] for row in app._gf_morphology.lookup(reference)
            if row['pos']=='noun' and row.get('case')=='gen'}
    nouns,_=lexicon(folder)
    if {nouns[lemma] for lemma in lemmas if lemma in nouns}!={match[2]}:
        raise PlanError('Wskazane słowo nie pasuje do podmiotu ostatniego zdania.')
    subject=parse(replacement,folder,'SubjectLabel',r'AsSubject \('+ENTITY_TREE+r'\)')
    return match[1]+subject.removeprefix('AsSubject ')+original[match.end():]


def location_context(text, folder):
    parts = re.fullmatch(r'(.+?),\s*ale\s+teraz\s+jest\s+(w\s+[^.!?]+)\.?', text.strip(), re.I)
    if not parts:
        return None
    previous = parse_statement(parts[1], folder)
    match = re.fullmatch(
        rf'(?:Event|TimedEventAt TodayPast) Yes (\({ENTITY_TREE}\)) Sleep '
        rf'\((Inside \({ENTITY_TREE}\))\)', previous
    )
    if not match:
        raise PlanError('Wskaż, kto spał i gdzie, przed częścią „ale teraz jest”.')
    current = parse(parts[2], folder, 'Place', rf'Inside \({ENTITY_TREE}\)')
    return {
        'tree': f'JoinBut ({previous}) (LocatedNow {match[1]} ({current}))',
        'locations': {'sleep': match[2], 'now': current},
    }


TIMELINE_KEY = 'gf_location_timeline_v1'
PERSON = r'[^\W\d_]+'
TIMELINE_START = re.compile(
    rf'({PERSON})\s+by(?:ł|ła)\s+(w\s+[^,.!?]+),\s*a\s+({PERSON})\s+'
    r'(?:by(?:ł|ła)\s+)?(w\s+[^.!?]+)\.?', re.I
)
MOVE = re.compile(
    rf'(?:potem\s+)?({PERSON})\s+posz(?:edł|ła)\s+(do\s+[^.!?]+)\.?', re.I
)
CORRECTION = re.compile(
    rf'pomyłka,?\s+(?:({PERSON})\s+)?posz(?:edł|ła)\s+(do\s+[^.!?]+)'
    r'(?:\.\s+(.+))?\.?', re.I
)
WHERE = re.compile(
    rf'(?:a\s+)?gdzie\s+(jest teraz|teraz jest|by(?:ł|ła) wcześniej)'
    rf'(?:\s+({PERSON}))?\s*\?', re.I
)
LEFT = re.compile(rf'(?:a\s+)?czy\s+({PERSON})\s+(?:też\s+)?wysz(?:edł|ła)\s*\?', re.I)


def timeline_person(name, people, fallback=None):
    if name and name.casefold() not in ('on', 'ona'):
        key = name.casefold()
    else:
        key = fallback or (next(iter(people)) if len(people) == 1 else None)
    if key not in people:
        raise PlanError('Podaj imię osoby, o którą chodzi.')
    return key


def timeline_review(text, state, people, folder):
    source = re.fullmatch(
        rf'skąd wiesz,? że ({PERSON}) jest (w\s+[^?.]+)[?.]?', text, re.I
    )
    if source:
        key = timeline_person(source[1], people)
        place = parse(source[2], folder, 'Place', rf'Inside \({ENTITY_TREE}\)')
        if people[key][-1] != place:
            return f'Według aktualnego zapisu ta osoba jest gdzie indziej. {linearize(people[key][-1], folder)}'
        messages = state.get('sources', {}).get(key, [])
        if messages and messages[-1]:
            return f'Z Twojej wiadomości: „{messages[-1]}”'
        return 'Mam zapisane miejsce, ale brakuje wiadomości źródłowej.'
    unknown = re.fullmatch(
        rf'czy ({PERSON}) na pewno nie wysz(?:edł|ła),? czy po prostu tego nie wiemy\?', text, re.I
    )
    if unknown:
        key = timeline_person(unknown[1], people)
        if len(people[key]) > 1:
            return 'W rozmowie podano zmianę miejsca tej osoby.'
        return 'Tego nie wiemy. Brak informacji o wyjściu nie oznacza, że ta osoba została na miejscu.'
    changes = re.match(r'(?:co|co się) zmieniło(?: się)? po (?:mojej )?poprawce\b', text, re.I)
    audit = re.match(r'sprawdź\b[^.?!]*\bmiejsca\s+obu osób\b', text, re.I)
    if not (changes or audit):
        return None
    revision = state.get('revision')
    if not revision:
        return 'W tym opisie nie zapisano jeszcze poprawki do porównania.'
    key = revision['person']
    before, after = revision['before'], revision['after']
    expected = {person: events[:] for person, events in before.items()}
    expected[key][-1] = revision['destination']
    if expected != after:
        return 'Porównałem zapisy sprzed korekty i po niej. Wykryłem zmianę poza wskazanym celem podróży.'
    old, new = (linearize(version[key][-1], folder).rstrip('.').lower()
                for version in (before, after))
    others = [f'{person.capitalize()} {linearize(events[-1], folder).rstrip(".").lower()}'
              for person, events in after.items() if person != key]
    result = (f'{key.capitalize()} — miejsce po podróży: {old} → {new}. '
              if old != new else f'{key.capitalize()} — poprawka powtarza zapisane miejsce: {new}. ')
    result += 'Wcześniejsze miejsca i zapisy pozostałych osób się zgadzają.'
    if others:
        result += ' Miejsca pozostałych osób po korekcie: ' + ', '.join(others) + '.'
    if audit:
        result = 'Porównałem zapisy sprzed korekty i po niej. ' + result
        if people != after:
            result += ' Od tej korekty pojawiły się kolejne zdarzenia.'
    return result


def timeline_answer(app, session, text, folder):
    state = app.store.state(session, TIMELINE_KEY) or {}
    people = {key: events[:] for key, events in state.get('people', {}).items()}
    last_move = state.get('last_move')
    revision = state.get('revision')
    sources = {key: state.get('sources', {}).get(key, [None] * len(events))[:]
               for key, events in people.items()}
    text = text.strip()
    if people:
        review = timeline_review(text, state, people, folder)
        if review is not None:
            return review
    first, _, remainder = text.partition('. ')
    start = TIMELINE_START.fullmatch(first)
    move = MOVE.fullmatch(remainder if start else text)
    correction = CORRECTION.fullmatch(text)
    where = WHERE.fullmatch(text)
    left = LEFT.fullmatch(text)
    if not start and (not people or not any((move, correction, where, left))):
        return None
    if start:
        if remainder and not move:
            raise PlanError('Podaj zmianę miejsca jako osobne zdarzenie.')
        people = {}
        sources = {}
        revision = None
        last_move = None
        for name, place in ((start[1], start[2]), (start[3], start[4])):
            key = name.casefold()
            if key in people:
                raise PlanError('Podaj różne imiona dla obu osób.')
            tree = parse(place, folder, 'Place', rf'Inside \({ENTITY_TREE}\)')
            people[key] = [tree]
            sources[key] = [first]
    if move or correction:
        change = move or correction
        key = timeline_person(change[1], people, last_move if correction and not change[1] else None)
        destination = parse(change[2], folder, 'Place', rf'Destination \({ENTITY_TREE}\)')
        place = 'Inside ' + destination.removeprefix('Destination ')
        if correction:
            if len(people[key]) < 2:
                raise PlanError('Dla tej osoby nie zapisano jeszcze podróży do poprawienia.')
            before = {person: events[:] for person, events in people.items()}
            people[key][-1] = place
            sources[key][-1] = text
            revision = {'person': key, 'before': before,
                        'after': {person: events[:] for person, events in people.items()},
                        'destination': place, 'source': text}
            where = WHERE.fullmatch(correction[3]) if correction[3] else None
            if correction[3] and not where:
                raise PlanError('Po poprawce zapytaj, gdzie ta osoba jest teraz albo gdzie była wcześniej.')
        else:
            people[key].append(place)
            sources[key].append(remainder if start else text)
            last_move = key
    if where:
        key = timeline_person(where[2], people, key if correction else None)
        events = people[key]
        earlier = 'wcześniej' in where[1].casefold()
        if earlier and len(events) < 2:
            return 'Nie podałeś wcześniejszego miejsca tej osoby.'
        answer = linearize(events[-2 if earlier else -1], folder)
    elif left:
        key = timeline_person(left[1], people)
        return 'Tak, podano zmianę miejsca.' if len(people[key]) > 1 else 'Nie podałeś, czy ta osoba wyszła.'
    else:
        answer = 'Zapisane.'
    app.store.state(session, TIMELINE_KEY, {'people': people, 'last_move': last_move, 'sources': sources, 'revision': revision})
    return answer


TIMED_PLACES_KEY = 'gf_timed_places_v1'
CLOCK = r'(\d{1,2}):(\d{2})'
TIMED_WHERE = re.compile(rf'gdzie by(?:ł|ła) ({PERSON}) o {CLOCK}\?', re.I)
TIMED_RESOLVE = re.compile(
    r'(?:tak,? (?:to poprawka|popraw zapis)|nie,? (?:zostaw pierwszy zapis|zostaw pierwszy))\.?', re.I
)


def clock_label(hour, minute):
    if int(hour) > 23 or int(minute) > 59:
        raise PlanError('Podaj godzinę w zakresie od 00:00 do 23:59.')
    return f'{int(hour):02d}:{minute}'


DAY = r'(\d{4}-\d{2}-\d{2}|poniedziałek|wtorek|środę|czwartek|piątek|sobotę|niedzielę)'
EVENT_DAY = rf'(?:(?:we?\s+)?{DAY}\s+)?'
EVENT_TIME = rf'(?:o\s+{CLOCK}|od\s+{CLOCK}\s+do\s+{CLOCK})'
EVENT_PERSON = rf'({PERSON})\s+by(?:ł|ła)'
EVENT_PLACE = r'(w\s+[^.!?]+?)'
PLACE_ORDERS = tuple(re.compile(pattern + r'\.?', re.I) for pattern in (
    rf'{EVENT_DAY}{EVENT_TIME}\s+{EVENT_PERSON}\s+{EVENT_PLACE}',
    rf'{EVENT_PERSON}\s+{EVENT_PLACE}\s+{EVENT_DAY}{EVENT_TIME}',
    rf'{EVENT_PERSON}\s+{EVENT_DAY}{EVENT_TIME}\s+{EVENT_PLACE}',
))


def read_place_event(text, folder):
    for index, pattern in enumerate(PLACE_ORDERS):
        match = pattern.fullmatch(text)
        if not match:
            continue
        fields = match.groups()
        if index == 0:
            day, hour, minute, sh, sm, eh, em, person, phrase = fields
        elif index == 1:
            person, phrase, day, hour, minute, sh, sm, eh, em = fields
        else:
            person, day, hour, minute, sh, sm, eh, em, phrase = fields
        if day is None and hour is None:
            raise PlanError('Dodaj datę albo dzień tygodnia do przedziału godzin.')
        place = parse(phrase, folder, 'Place', rf'Inside \({ENTITY_TREE}\)')
        return day, hour, minute, sh, sm, eh, em, person, place
    return None


def minute_of_day(hour, minute):
    clock_label(hour, minute)
    return int(hour) * 60 + int(minute)


def display_minute(value):
    return f'{value // 60:02d}:{value % 60:02d}'


def interval_overlap(start, end, other_start, other_end):
    low, high = max(start, other_start), min(end, other_end)
    if low < high or (
        low == high and (
            start == end and other_start <= start < other_end
            or other_start == other_end and start <= other_start < end
            or start == end == other_start == other_end
        )
    ):
        return low, high
    return None


def period_label(start, end):
    return display_minute(start) if start == end else f'{display_minute(start)}–{display_minute(end)}'


def dated_place_answer(app, session, event, text):
    day, hour, minute, start_hour, start_minute, end_hour, end_minute, person, place = event
    day = day.casefold()
    if day[0].isdigit():
        try:
            day = date.fromisoformat(day).isoformat()
        except ValueError as error:
            raise PlanError('Podaj poprawną datę w formacie RRRR-MM-DD.') from error
    point = hour is not None
    start = minute_of_day(hour, minute) if point else minute_of_day(start_hour, start_minute)
    end = start if point else minute_of_day(end_hour, end_minute)
    if not point and end <= start:
        raise PlanError('Koniec przedziału musi wypadać po początku tego samego dnia.')
    state = app.store.state(session, TIMED_PLACES_KEY) or {}
    dated = dict(state.get('dated', {}))
    key = f'{day} {person.casefold()}'
    events = dated.get(key, [])
    for saved in events:
        if (start, end, place) == (saved['start'], saved['end'], saved['place']):
            return 'Ten zapis już istnieje.'
        overlap = interval_overlap(start, end, saved['start'], saved['end'])
        if overlap and place != saved['place']:
            period = period_label(*overlap)
            raise PlanError(
                f'Konflikt miejsca dla {person} ({day}) w czasie {period}. '
                f'Pierwszy zapis: „{saved["source"]}”. Drugi zapis: „{text}”. '
                'Podaj skorygowany dzień, przedział godzin lub miejsce.'
            )
    dated[key] = [*events, {'start': start, 'end': end, 'place': place, 'source': text}]
    app.store.state(session, TIMED_PLACES_KEY, {**state, 'dated': dated})
    return 'Zapisane jako osobne zdarzenie.'


def timed_place_answer(app, session, text, folder):
    text = text.strip()
    event = read_place_event(text, folder)
    if event and event[0]:
        return dated_place_answer(app, session, event, text)
    question = TIMED_WHERE.fullmatch(text)
    state = app.store.state(session, TIMED_PLACES_KEY) or {}
    pending = state.get('pending')
    resolve = TIMED_RESOLVE.fullmatch(text) if pending else None
    if not (event or question or resolve):
        return None
    entries = dict(state.get('entries', {}))
    if question:
        key = question[1].casefold() + ' ' + clock_label(question[2], question[3])
        entry = entries.get(key)
        if not entry:
            return 'Nie mam zapisanego miejsca tej osoby o tej godzinie.'
        answer = linearize(entry['place'], folder)
        return f'Pierwszy zapis: {answer} Czekam na rozstrzygnięcie sprzeczności.' if pending and pending['key'] == key else answer
    if resolve:
        accept = text.casefold().startswith('tak')
        if accept:
            entries[pending['key']] = pending['candidate']
        app.store.state(session, TIMED_PLACES_KEY, {**state, 'entries': entries, 'pending': None})
        return 'Poprawiłem zapis zgodnie z drugą wiadomością.' if accept else 'Zachowałem pierwszy zapis.'
    _, hour, minute, _, _, _, _, person, place = event
    time = clock_label(hour, minute)
    key = person.casefold() + ' ' + time
    previous = entries.get(key)
    candidate = {'place': place, 'source': text}
    if previous and previous['place'] != place:
        if pending and pending != {'key': key, 'candidate': candidate}:
            raise PlanError('Najpierw rozstrzygnij poprzednią sprzeczność, wybierając pierwszy albo drugi zapis.')
        app.store.state(session, TIMED_PLACES_KEY,
                        {**state, 'entries': entries, 'pending': {'key': key, 'candidate': candidate}})
        raise PlanError(
            f'Mam dwa różne miejsca dla tej samej osoby o {time}. '
            f'Pierwszy zapis: „{previous["source"]}”. Drugi zapis: „{text}”. '
            'Czy druga wiadomość poprawia pierwszą? Odpowiedz „Tak, to poprawka” albo „Nie, zostaw pierwszy zapis”.'
        )
    if previous:
        return 'To miejsce jest już zapisane dla tej osoby o tej godzinie.'
    entries[key] = candidate
    app.store.state(session, TIMED_PLACES_KEY, {**state, 'entries': entries, 'pending': pending})
    return 'Zapisane jako osobne zdarzenie.'


MEETINGS_KEY = 'gf_meetings_v1'
MEETING_TITLE = r'„(?P<title>[^”]+)”|"(?P<quoted>[^"]+)"'
MEETING_SPAN = (
    r'(?:w dniu\s+(?P<day>\d{4}-\d{2}-\d{2})\s+)?'
    r'od\s+(?P<start_hour>\d{1,2}):(?P<start_minute>\d{2})\s+'
    r'do\s+(?P<end_hour>\d{1,2}):(?P<end_minute>\d{2})'
)
MEETING_INPUTS = tuple(re.compile(pattern, re.I) for pattern in (
    rf'(?:zapisz\s+)?spotkanie\s+(?:{MEETING_TITLE})\s+{MEETING_SPAN}',
    rf'{MEETING_SPAN}\s+mam\s+spotkanie\s+(?:{MEETING_TITLE})',
    rf'(?P<edit>przełóż)\s+spotkanie\s+(?:{MEETING_TITLE})\s+{MEETING_SPAN}',
))
MEETING_WHEN = re.compile(rf'kiedy (?:jest )?spotkanie\s+(?:{MEETING_TITLE}|(?P<plain>[^"„”.?!]+))', re.I)
MEETING_WHAT = re.compile(rf'co mam\s+(?:(?:w dniu\s+)?(\d{{4}}-\d{{2}}-\d{{2}}|dziś|dzisiaj|jutro|pojutrze)\s+)?o\s+{CLOCK}', re.I)


def meeting_day(raw):
    if raw is None:
        return ''
    try:
        return date.fromisoformat(raw).isoformat()
    except ValueError as error:
        raise PlanError('Podaj poprawną datę w formacie RRRR-MM-DD.') from error


def meeting_title(match):
    return ' '.join((match['title'] or match['quoted'] or match.groupdict().get('plain')).split())


NATURAL_CLOCK = r'(\d{1,2})(?::(\d{2}))?'
NATURAL_SPAN = re.compile(
    rf'(?:(dziś|dzisiaj|jutro|pojutrze)\s+)?od\s+{NATURAL_CLOCK}\s+do\s+{NATURAL_CLOCK}'
    r'\s+mam\s+([^"„”.?!]{1,100})', re.I
)
MEETING_SHIFT = re.compile(rf'(?:przesuń|przełóż)\s+(.+?)\s+na\s+{NATURAL_CLOCK}', re.I)


def natural_day(marker, inherited=''):
    if not marker:
        return inherited
    offset = {'dziś': 0, 'dzisiaj': 0, 'jutro': 1, 'pojutrze': 2}[marker.casefold()]
    return (date.today() + timedelta(days=offset)).isoformat()


MEETING_SELECTION = re.compile(
    r'(?:ten\s+)?(?:z\s+|w dniu\s+)?(\d{4}-\d{2}-\d{2}|dziś|dzisiaj|jutro|pojutrze|dzisiejszy|jutrzejszy|pojutrzejszy)', re.I
)
MEETING_SELECTION_DAYS = {'dzisiejszy': 'dziś', 'jutrzejszy': 'jutro', 'pojutrzejszy': 'pojutrze'}


def meeting_offset(day):
    return date.fromisoformat(day).toordinal() * 1440 if day else 0


def meeting_period(day, start, end):
    if end < 1440:
        return period_label(start, end)
    first = date.fromisoformat(day) + timedelta(days=start // 1440)
    last = date.fromisoformat(day) + timedelta(days=end // 1440)
    return f'{display_minute(start % 1440)}–{display_minute(end % 1440)} ({first} → {last})'


def meeting_description(entry):
    return f'{entry["day"] or "bez podanej daty"}, {meeting_period(entry["day"], entry["start"], entry["end"])}'


def save_meeting(entries, title, day, start, end, text, index_to_edit=None):
    if not title or not 0 <= start < 1440 or not 0 < end - start < 1440:
        raise PlanError('Podaj nazwę i przedział krótszy niż doba.')
    if end >= 1440 and not day:
        raise PlanError('Podaj datę spotkania, aby sprawdzić kolizje po północy.')
    offset = meeting_offset(day)
    for index, entry in enumerate(entries):
        if index == index_to_edit or bool(entry['day']) != bool(day):
            continue
        if (entry['title'].casefold(), entry['day'], entry['start'], entry['end']) == (title.casefold(), day, start, end):
            return False
        other = meeting_offset(entry['day'])
        overlap = interval_overlap(start + offset, end + offset, entry['start'] + other, entry['end'] + other)
        if overlap:
            low, high = (value - offset for value in overlap)
            raise PlanError(
                f'Kolizja planu ze spotkaniem „{entry["title"]}” w czasie {meeting_period(day, low, high)}. '
                f'Proponowany termin: {meeting_period(day, start, end)}. Zapis: „{entry["source"]}”. Podaj inny przedział.'
            )
    candidate = {'title': title, 'day': day, 'start': start, 'end': end, 'source': text.strip()}
    if index_to_edit is not None:
        entries[index_to_edit] = candidate
    else:
        entries.append(candidate)
    return True


def edit_meeting(app, session, state, entries, index, start, end, source):
    before = entries[index]
    if (before['start'], before['end']) == (start, end):
        return 'Spotkanie ma już ten termin.'
    if not save_meeting(entries, before['title'], before['day'], start, end, source, index):
        raise PlanError('Ten termin jest już przypisany do spotkania o tej nazwie.')
    revision = {'index': index, 'before': before, 'after': entries[index]}
    app.store.state(session, MEETINGS_KEY, {**state, 'entries': entries, 'pending': None, 'revision': revision})
    return f'Przełożyłem spotkanie na {meeting_period(before["day"], start, end)}.'


def meeting_answer(app, session, text):
    cleaned = text.strip().rstrip('.?')
    when = MEETING_WHEN.fullmatch(cleaned)
    what = MEETING_WHAT.fullmatch(cleaned) if text.rstrip().endswith('?') else None
    match = next((match for pattern in MEETING_INPUTS if (match := pattern.fullmatch(cleaned))), None)
    state = app.store.state(session, MEETINGS_KEY) or {}
    entries = list(state.get('entries', []))
    revision = state.get('revision')
    if entries and re.fullmatch(r'cofnij (?:ostatnią )?zmianę spotkania', cleaned, re.I):
        if not revision:
            return 'Nie ma zmiany spotkania do cofnięcia.'
        before, after = revision['before'], revision['after']
        index = revision['index']
        if entries[index] != after:
            raise PlanError('Spotkanie zmieniło się od ostatniej korekty.')
        if not save_meeting(entries, before['title'], before['day'], before['start'], before['end'], before['source'], index):
            raise PlanError('Poprzedni termin jest już przypisany do spotkania o tej nazwie.')
        app.store.state(session, MEETINGS_KEY, {**state, 'entries': entries, 'pending': None, 'revision': None})
        return f'Przywróciłem termin „{before["title"]}”: {meeting_description(before)}.'
    if entries and re.fullmatch(r'co zmieniło się w (?:ostatnim )?terminie spotkania|pokaż ostatnią zmianę spotkania', cleaned, re.I):
        if not revision:
            return 'Nie ma zapisanej zmiany terminu spotkania.'
        before, after = revision['before'], revision['after']
        return (f'„{after["title"]}”: {meeting_description(before)} → {meeting_description(after)}. '
                f'Poprzedni zapis: „{before["source"]}”. Korekta: „{after["source"]}”.')
    pending = state.get('pending')
    selection = MEETING_SELECTION.fullmatch(cleaned) if pending else None
    if selection:
        raw = selection[1].casefold()
        day = natural_day(MEETING_SELECTION_DAYS.get(raw, raw)) if raw.isalpha() else meeting_day(raw)
        matches = [index for index, entry in enumerate(entries)
                   if entry['title'].casefold() == pending['title'] and entry['day'] == day]
        if len(matches) != 1:
            raise PlanError('Ta data nie wskazuje jednego spotkania. Podaj inną datę.')
        index = matches[0]
        entry = entries[index]
        start = pending['start']
        return edit_meeting(app, session, state, entries, index, start,
                            start + entry['end'] - entry['start'], pending['source'] + ' / ' + text.strip())
    natural = [NATURAL_SPAN.fullmatch(part.strip()) for part in re.split(r'\.\s+', cleaned)]
    if natural and all(natural):
        day = ''
        count = 0
        for clause in natural:
            marker, sh, sm, eh, em, title = clause.groups()
            day = natural_day(marker, day)
            start, end = minute_of_day(sh, sm or '00'), minute_of_day(eh, em or '00')
            count += save_meeting(entries, title.strip(), day, start, end + (1440 if end < start else 0), clause[0])
        if not count:
            return 'Te spotkania są już zapisane.'
        app.store.state(session, MEETINGS_KEY, {**state, 'entries': entries})
        return f'Zapisane spotkania: {count}.'
    shift = MEETING_SHIFT.fullmatch(cleaned) if entries else None
    if shift:
        title, hour, minute = shift.groups()
        key = title.strip('„”" ').casefold()
        matches = [index for index, entry in enumerate(entries) if entry['title'].casefold() == key]
        start = minute_of_day(hour, minute or '00')
        if not matches:
            raise PlanError('Nie mam zapisanego spotkania o tej nazwie.')
        if len(matches) > 1:
            dates = sorted({entries[index]['day'] or 'bez daty' for index in matches})
            app.store.state(session, MEETINGS_KEY, {**state, 'pending': {'title': key, 'start': start, 'source': text.strip()}})
            raise PlanError('Które spotkanie przełożyć? Podaj datę. Możliwe zapisy: ' + ', '.join(dates) + '.')
        index = matches[0]
        entry = entries[index]
        return edit_meeting(app, session, state, entries, index, start,
                            start + entry['end'] - entry['start'], text)
    if not (match or when or (what and entries)):
        return None
    if when:
        title = meeting_title(when).casefold()
        matches = [entry for entry in entries if entry['title'].casefold() == title]
        if not matches:
            return 'Nie mam zapisanego spotkania o tej nazwie.'
        return '; '.join(
            f'{entry["title"]}: {meeting_description(entry)}. Zapis: „{entry["source"]}”'
            for entry in matches
        )
    if what:
        day, hour, minute = what.groups()
        day = natural_day(day) if day and day.isalpha() else meeting_day(day)
        point = minute_of_day(hour, minute)
        query = point + meeting_offset(day)
        matches = []
        for entry in entries:
            offset = meeting_offset(entry['day'])
            probes = (query,) if day else (offset + point, offset + point + 1440)
            if any(interval_overlap(probe, probe, entry['start'] + offset, entry['end'] + offset)
                   for probe in probes):
                matches.append(entry)
        if not matches:
            return 'Nie mam zapisanego spotkania w tym czasie.'
        return '; '.join(f'{entry["title"]} ({meeting_description(entry)})' for entry in matches) + '.'
    title = meeting_title(match)
    day = meeting_day(match['day'])
    start = minute_of_day(match['start_hour'], match['start_minute'])
    end = minute_of_day(match['end_hour'], match['end_minute'])
    if end < start:
        end += 1440
    candidates = [index for index, entry in enumerate(entries)
                  if entry['title'].casefold() == title.casefold() and (not day or day == entry['day'])]
    editing = match.groupdict().get('edit')
    if editing and len(candidates) != 1:
        raise PlanError('Wskaż jedno zapisane spotkanie. Jeśli nazwa się powtarza, podaj jego datę.')
    if editing:
        return edit_meeting(app, session, state, entries, candidates[0], start, end, text)
    if not save_meeting(entries, title, day, start, end, text):
        return 'To spotkanie jest już zapisane.'
    app.store.state(session, MEETINGS_KEY, {**state, 'entries': entries})
    return 'Zapisałem spotkanie w rozmowie.'


def route(app,text,data,session):
    m=re.match(r'^\s*(?:ułóż|uloz|złóż|zloz)\s+zdanie\s+z\s+planu\s*:\s*',text,re.I)
    change=re.match(r'^\s*(?:(zmień na liczbę mnogą)|(zmień na liczbę pojedynczą)|(zaprzecz zdaniu)|(usuń negację ze zdania))\s*:\s*',text,re.I)
    verb_change=re.match(r'^\s*zmień czasownik na\s+([^\W\d_]+)\s*:\s*',text,re.I)
    if data.get('files') or data.get('use_material') or data.get('paths'):
        return None
    folder = Path(app.root) / 'tools/gf_sentence'
    try:
        meeting = meeting_answer(app, session, text)
        if meeting is not None:
            return dict(status='meeting_plan_result', answer=meeting, answer_language='pl',
                        execution_record=dict(schema='tsi.meeting-plan/1'))
        timeline = timed_place_answer(app, session, text, folder)
        if timeline is None:
            timeline = timeline_answer(app, session, text, folder)
    except PlanError as error:
        return dict(status='needs_clarification', answer=str(error), missing=['location_timeline'])
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return dict(status='needs_clarification', answer='Nie udało się uruchomić polskiej gramatyki GF.', missing=['gf_runtime'])
    if timeline is not None:
        return dict(status='sentence_plan_result', answer=timeline, output_verified=True,
                    answer_language='pl', execution_record=dict(engine='GF', schema='tsi.location-timeline/1'))
    temporal_request = re.fullmatch(
        r"\s*powiedz\s*,?\s+że\s+(.+?)\s*", text, re.I
    )
    if temporal_request and not re.search(r'\b(?:teraz|dziś)\b', temporal_request[1], re.I):
        temporal_request = None
    context = app.store.state(session, STATE_KEY) or {}
    previous = context.get('tree')
    locations = context.get('locations', {})
    question = re.fullmatch(
        r'\s*(?:a\s+)?gdzie\s+(jest teraz|teraz jest|spał(?:a|o|y)?(?: wcześniej)?)[? .]*', text, re.I
    ) if locations else None
    description = not (m or change or verb_change or temporal_request) and re.search(
        r',\s*ale\s+teraz\s+jest\s+w\s+', text, re.I
    ) and re.match(r'^\s*[^?!]+\bspał(?:a|y|o)?\b', text, re.I)

    suggested=None if m or change or verb_change else suggestion(text,previous)
    statement=not (m or change or verb_change or suggested) and re.fullmatch(
        r'\s*(?:[^\W\d_]+\s+){1,4}(?:zasn|spa)[^\W\d_]*\s+w(?:\s+[^\W\d_]+){1,4}\.?\s*',text,re.I)
    if not (m or change or verb_change or suggested or statement or temporal_request or question or description):
        if previous:
            app.store.state(session,STATE_KEY,{})
        return None
    original=None
    new_context = None
    try:
        folder=Path(app.root)/'tools/gf_sentence'
        if question:
            expression = locations['now' if 'teraz' in question[1].casefold() else 'sleep']
            return dict(status='sentence_plan_result', answer=linearize(expression, folder),
                        output_verified=True, answer_language='pl',
                        execution_record=dict(engine='GF', tree=expression, source_tree=previous))
        if description:
            new_context = location_context(text, folder)
            if new_context is None:
                raise PlanError('Podaj oba miejsca w jednym zdaniu.')
            expression = new_context['tree']
        elif change:
            original=parse_statement(text[change.end():],folder)
            expression=edit(original,('Many','Single','No','Yes')[change.lastindex-1])
        elif verb_change:
            original=parse_statement(text[verb_change.end():],folder)
            verbs=ACTIONS if original.startswith('ActOn ') else MOTION
            verb=symbol(verbs,verb_change[1].casefold())
            expression=re.sub(r'^((?:Event|ActOn) (?:Yes|No) \([^()]+\) )[A-Za-z]+',
                              lambda match:match[1]+verb,original,count=1)
        elif suggested:
            sentence,operation,arguments=suggested
            original=parse_statement(sentence,folder) if sentence else previous
            if original.startswith(JOIN_PREFIXES):
                raise PlanError('Podaj część zdania, którą mam przekształcić.')
            if operation=='subject':
                expression=replace_subject(app,original,*arguments,folder)
            elif operation=='place':
                place=parse(arguments,folder,'Place',r'Inside \('+ENTITY_TREE+r'\)')
                expression=re.sub(r' \(Inside \([^()]+\)\)$',lambda _:' ('+place+')',original)
            else:
                expression=edit(original,operation)
        elif temporal_request:
            expression = parse_temporal_request(temporal_request[1], folder)
        elif statement:
            expression=parse_statement(text,folder)
        else:
            if len(text)-m.end()>1500:
                raise PlanError('Podaj pojedynczy plan do 1500 znaków.')
            expression=tree(json.loads(text[m.end():]),*lexicon(folder))
        answer=linearize(expression,folder)
    except json.JSONDecodeError:
        return dict(status='needs_clarification',answer='Podaj plan JSON z polami „podmiot” i „czasownik”.',missing=['valid_sentence_plan'])
    except PlanError as error:
        return dict(status='needs_clarification',answer=str(error),missing=['valid_sentence_plan'])
    except (OSError,subprocess.SubprocessError,UnicodeError):
        return dict(status='needs_clarification',answer='Nie udało się uruchomić polskiej gramatyki GF.',missing=['gf_runtime'])
    app.store.state(session,STATE_KEY,new_context or dict(tree=expression))
    return dict(status='sentence_plan_result',answer=answer,output_verified=True,answer_language='pl',
                execution_record=dict(schema='tsi.polish-sentence-plan/1',engine='GF',tree=expression,source_tree=original,
                                      suggestion=suggested[1] if suggested else None,tense=None if expression.startswith(JOIN_PREFIXES) else
                                      'present' if expression.split()[1] in ('NowPresent','TodayPresent') else 'past',person=3))

