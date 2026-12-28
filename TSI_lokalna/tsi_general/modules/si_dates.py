"""Moduł dat i terminów SI: różnica dni, data po/przed N dniach/tygodniach/miesiącach/latach, dzień tygodnia, terminy.
Rozpoznaje daty: 2026-02-01, 01.02.2026, 1 lutego 2026, 1 February 2026, February 1, 2026 (oraz „dziś/today”).
Wynik liczony kalendarzem Pythona i sprawdzany niezależnie (numer dnia juliańskiego, kongruencja Zellera,
własna reguła lat przestępnych). Nieistniejąca data (31 lutego) -> błąd, nie zgadywanie.
Miesiące dodawane jak w kodeksie cywilnym (art. 112): brak takiego dnia w miesiącu -> ostatni dzień miesiąca."""
import re, datetime as dt, unicodedata

PL_M = ['stycz', 'lut', 'mar', 'kwie', 'maj', 'czerw', 'lip', 'sierp', 'wrze', 'paz', 'listop', 'grud']
EN_M = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december']
PL_DAYS = ['poniedziałek', 'wtorek', 'środa', 'czwartek', 'piątek', 'sobota', 'niedziela']
EN_DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
UNIT = {'d': r'dni|dzień|dzien|dnia|days?', 'w': r'tydzień|tydzien|tygodni[ea]?|weeks?', 'm': r'miesiąc[ea]?|miesiecy|miesięcy|miesiac[ea]?|months?',
        'y': r'rok|lata|lat|roku|years?'}


def fold(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s.lower().replace('ł', 'l')) if not unicodedata.combining(c))


def _month(word):
    f = fold(word)
    for i, p in enumerate(PL_M):
        if f.startswith(p) and not (p == 'mar' and f.startswith('marz')): return i + 1
    if f.startswith('marz'): return 3
    for i, m in enumerate(EN_M):
        if len(f) >= 3 and m.startswith(f[:max(3, len(f))]) or f == m: return i + 1
    return None


MW = r'[A-Za-zżźćńółęąśŻŹĆŃÓŁĘĄŚ]{3,}'
DATE_RE = re.compile(rf'(?P<iso>\b\d{{4}}-\d{{1,2}}-\d{{1,2}}\b)|(?P<dot>\b\d{{1,2}}[./]\d{{1,2}}[./]\d{{4}}\b)'
                     rf'|(?P<dmy>\b\d{{1,2}}\.?\s+{MW}\s+\d{{4}}\b)|(?P<mdy>\b{MW}\s+\d{{1,2}},?\s+\d{{4}}\b)'
                     r'|(?P<today>\b(?:dziś|dzis|dzisiaj|today|teraz|now)\b)', re.I)


def find_dates(text):
    """lista (pozycja, data albo ValueError-tekst)"""
    out = []
    for m in DATE_RE.finditer(text):
        g = m.lastgroup; s = m.group(0)
        try:
            if g == 'iso': y, mo, d = map(int, s.split('-'))
            elif g == 'dot': d, mo, y = map(int, re.split(r'[./]', s))
            elif g == 'dmy':
                p = s.replace('.', ' ').split(); mo = _month(p[1])
                if not mo: continue
                d, y = int(p[0]), int(p[2])
            elif g == 'mdy':
                p = s.replace(',', ' ').split(); mo = _month(p[0])
                if not mo: continue
                d, y = int(p[1]), int(p[2])
            else:
                out.append((m.start(), dt.date.today(), s)); continue
            out.append((m.start(), dt.date(y, mo, d), s))
        except ValueError:
            out.append((m.start(), f'Taka data nie istnieje: {s}', s))
    return out


# --- niezależny walidator ---
def _leap(y): return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
def _mlen(y, m): return [31, 29 if _leap(y) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]
def _jdn(y, m, d):
    a = (14 - m) // 12; yy = y + 4800 - a; mm = m + 12 * a - 3
    return d + (153 * mm + 2) // 5 + 365 * yy + yy // 4 - yy // 100 + yy // 400 - 32045
def _from_jdn(j):
    a = j + 32044; b = (4 * a + 3) // 146097; c = a - 146097 * b // 4; d = (4 * c + 3) // 1461; e = c - 1461 * d // 4; m = (5 * e + 2) // 153
    return (100 * b + d - 4800 + m // 10, m + 3 - 12 * (m // 10), e - (153 * m + 2) // 5 + 1)
def _zeller(y, m, d):  # 0 = poniedziałek
    if m < 3: m += 12; y -= 1
    h = (d + 13 * (m + 1) // 5 + y % 100 + (y % 100) // 4 + (y // 100) // 4 + 5 * (y // 100)) % 7
    return (h + 5) % 7


def add_months(d, n):
    k = d.month - 1 + n; y = d.year + k // 12; m = k % 12 + 1
    import calendar
    return dt.date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def _check_add_months(d, n, res):
    k = d.year * 12 + d.month - 1 + n; y, m = divmod(k, 12)
    return (res.year, res.month, res.day) == (y, m + 1, min(d.day, _mlen(y, m + 1)))


def answer(text):
    pl = not re.search(r'\b(what|how|days?|after|before|between|week|date|add|from|until)\b', text, re.I)
    dates = find_dates(text)
    bad = [x for _, x, _ in dates if isinstance(x, str)]
    if bad: return {'answer': bad[0] if pl else bad[0].replace('Taka data nie istnieje', 'No such date'), 'state': 'uncertain'}
    if not dates:
        return {'answer': 'Nie widzę daty w poleceniu. Podaj ją np. jako 2026-02-01 albo 1 lutego 2026.' if pl else
                'No date found. Write it e.g. as 2026-02-01 or 1 February 2026.', 'state': 'uncertain'}
    f = fold(text); days_pl = lambda d: f'{d.isoformat()} ({PL_DAYS[d.weekday()] if pl else EN_DAYS[d.weekday()]})'
    # dzień tygodnia
    if re.search(r'dzien tygodnia|day of the week|what day|jaki to dzien|ktory to dzien', f) and len(dates) == 1:
        d = dates[0][1]; w = d.weekday(); ok = _zeller(d.year, d.month, d.day) == w
        name = PL_DAYS[w] if pl else EN_DAYS[w]
        return {'answer': f'{d.isoformat()}: {name}', 'value': name, 'state': 'confirmed' if ok else 'uncertain', 'validator': 'Zeller'}
    # data +/- okres
    m = re.search(rf'(\d+)\s*({"|".join(UNIT.values())})\b', text, re.I)
    if m and len(dates) == 1:
        n = int(m.group(1)); u = next(k for k, v in UNIT.items() if re.fullmatch(v, m.group(2), re.I))
        sign = -1 if re.search(r'\b(przed|wczesniej|minus|odejmij|odjac|before|earlier|ago|subtract)\b', f) else 1
        d = dates[0][1]
        if u in 'dw':
            k = n * (7 if u == 'w' else 1) * sign; res = d + dt.timedelta(k)
            ok = _from_jdn(_jdn(d.year, d.month, d.day) + k) == (res.year, res.month, res.day)
        else:
            k = n * (12 if u == 'y' else 1) * sign; res = add_months(d, k); ok = _check_add_months(d, k, res)
        clamp = u in 'my' and res.day != d.day
        note = ('\n(Ten miesiąc nie ma dnia ' + str(d.day) + ' — przyjęto ostatni dzień miesiąca, jak w art. 112 k.c.)' if pl else
                f'\n(The month has no day {d.day}; the last day of the month is used.)') if clamp else ''
        if pl and re.search(r'termin', f) and res.weekday() >= 5:
            nxt = res + dt.timedelta(7 - res.weekday())
            note += f'\n(Termin przypada w {"sobotę" if res.weekday() == 5 else "niedzielę"}. Wg art. 115 k.c. upływa w najbliższy dzień roboczy: {days_pl(nxt)}; świąt nie sprawdzam.)'
        return {'answer': f'{d.isoformat()} {"+" if sign > 0 else "−"} {m.group(0)} = {days_pl(res)}{note}', 'value': res.isoformat(),
                'state': 'confirmed' if ok else 'uncertain', 'validator': 'JDN / własny kalendarz'}
    # różnica
    if len(dates) == 1 and re.search(r'\b(ile dni|how many days|days until|do\b|until|zostalo|pozostalo)', f):
        dates = [(-1, dt.date.today(), 'dziś')] + dates
    if len(dates) == 2:
        a, b = dates[0][1], dates[1][1]; k = (b - a).days
        ok = _jdn(b.year, b.month, b.day) - _jdn(a.year, a.month, a.day) == k
        w = f' ({abs(k) // 7} tyg. i {abs(k) % 7} {"dzień" if abs(k) % 7 == 1 else "dni"})' if pl and abs(k) >= 7 else (f' ({abs(k) // 7} weeks and {abs(k) % 7} days)' if abs(k) >= 7 else '')
        txt = (f'Od {a.isoformat()} do {b.isoformat()}: {abs(k)} dni{w}' if pl else f'From {a.isoformat()} to {b.isoformat()}: {abs(k)} days{w}')
        if dates[0][2] == 'dziś': txt += '\n(Liczone od dzisiejszej daty komputera.)' if pl else '\n(Counted from the computer\'s current date.)'
        return {'answer': txt, 'value': str(abs(k)), 'state': 'confirmed' if ok else 'uncertain', 'validator': 'JDN'}
    return {'answer': 'Nie rozpoznaję polecenia dla dat. Przykłady: „Ile dni między 2026-02-01 a 2026-11-14?”, „30 dni po 15 marca 2026”, „Jaki dzień tygodnia był 1 lutego 2026?”.' if pl else
            'Unrecognised date command. Examples: "How many days between 2026-02-01 and 2026-11-14?", "90 days after 2026-10-07".', 'state': 'uncertain'}


TRIGGER = re.compile(r'\b(ile dni|ile tygodni|dzień tygodnia|dzien tygodnia|jaka data|jaki dzień|termin|dodaj\s+\d+\s+(?:dni|miesi|tygod|lat)|\d+\s+(?:dni|tygodni|miesięcy|miesiecy|lat|days|weeks|months|years)\s+(?:po|przed|od|after|before|from)|plus\s+\d+\s+(?:dni|miesi|tygod|rok|lat)|how many days|day of the week|what date|days? (?:after|before|until|between))', re.I)


# ---------- dzisiejsza data i święta w Polsce ----------
TODAY_RX = re.compile(r'^\s*(?:jak[aią]\s+(?:jest\s+)?(?:dzi[sś]|dzisiaj)\s+data|jaka\s+(?:jest\s+)?dzisiejsza\s+data|jaki\s+(?:jest\s+)?(?:dzi[sś]|dzisiaj)\s+dzie[nń](?:\s+tygodnia)?|'
                      r'kt[oó]ry\s+(?:jest\s+)?(?:dzi[sś]|dzisiaj)|(?:dzi[sś]|dzisiaj)\s+jest\s+kt[oó]ry|what(?:\'s|\s+is)\s+(?:the\s+)?(?:date|day)\s+today|'
                      r'what\s+day\s+is\s+(?:it\s+)?today|today\'?s\s+date)\s*\??\s*$', re.I)
HOLIDAY_NAMES = {'nowy rok': 'Nowy Rok', 'trzech króli': 'Święto Trzech Króli', 'trzech kroli': 'Święto Trzech Króli', 'objawienie': 'Święto Trzech Króli',
                 'wielkanoc': 'Wielkanoc', 'wielkanocny': 'Poniedziałek Wielkanocny', 'lany poniedziałek': 'Poniedziałek Wielkanocny',
                 'święto pracy': 'Święto Pracy', 'swieto pracy': 'Święto Pracy', '3 maja': 'Święto Konstytucji 3 Maja', 'konstytucji': 'Święto Konstytucji 3 Maja',
                 'zielone świątki': 'Zielone Świątki', 'zielone swiatki': 'Zielone Świątki', 'zesłanie ducha': 'Zielone Świątki',
                 'boże ciało': 'Boże Ciało', 'boze cialo': 'Boże Ciało', 'wniebowzięcie': 'Wniebowzięcie NMP', '15 sierpnia': 'Wniebowzięcie NMP',
                 'wszystkich świętych': 'Wszystkich Świętych', 'wszystkich swietych': 'Wszystkich Świętych', 'niepodległości': 'Narodowe Święto Niepodległości',
                 'niepodleglosci': 'Narodowe Święto Niepodległości', 'wigilia': 'Wigilia Bożego Narodzenia', 'boże narodzenie': 'Boże Narodzenie (pierwszy dzień)',
                 'boze narodzenie': 'Boże Narodzenie (pierwszy dzień)', 'drugi dzień świąt': 'Boże Narodzenie (drugi dzień)', 'popielec': 'Popielec (dzień roboczy)',
                 'tłusty czwartek': 'Tłusty czwartek (dzień roboczy)', 'tlusty czwartek': 'Tłusty czwartek (dzień roboczy)'}
HOLIDAYS_RX = re.compile(r'(?:\b[sś]wi[eę]t[aąo]?\b|[sś]wi[aą]t|dni\s+wolne|dzie[nń]\s+wolny|wolne\s+od\s+pracy|holidays?)', re.I)


def easter_meeus(y):
    """Wielkanoc (kalendarz gregoriański) — algorytm Meeusa/Jonesa/Butchera"""
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25; g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31; day = (h + l - 7 * m + 114) % 31 + 1
    return dt.date(y, month, day)


def easter_gauss(y):
    """Wielkanoc — niezależnie: algorytm Gaussa z poprawkami (walidator)"""
    a, b, c = y % 19, y % 4, y % 7
    k = y // 100; p = (13 + 8 * k) // 25; q = k // 4
    M = (15 - p + k - q) % 30; N = (4 + k - q) % 7
    d = (19 * a + M) % 30; e = (2 * b + 4 * c + 6 * d + N) % 7
    if d == 29 and e == 6: return dt.date(y, 4, 19)
    if d == 28 and e == 6 and (11 * M + 11) % 30 < 19: return dt.date(y, 4, 18)
    day = 22 + d + e
    return dt.date(y, 3, day) if day <= 31 else dt.date(y, 4, day - 31)


def holidays_pl(y):
    """dni wolne od pracy w Polsce wg ustawy o dniach wolnych od pracy (Wigilia wolna od 2025) + ruchome święta z Wielkanocy"""
    e = easter_meeus(y); D = dt.timedelta
    out = [(dt.date(y, 1, 1), 'Nowy Rok'), (dt.date(y, 1, 6), 'Święto Trzech Króli'), (e, 'Wielkanoc'), (e + D(1), 'Poniedziałek Wielkanocny'),
           (dt.date(y, 5, 1), 'Święto Pracy'), (dt.date(y, 5, 3), 'Święto Konstytucji 3 Maja'), (e + D(49), 'Zielone Świątki'),
           (e + D(60), 'Boże Ciało'), (dt.date(y, 8, 15), 'Wniebowzięcie NMP'), (dt.date(y, 11, 1), 'Wszystkich Świętych'),
           (dt.date(y, 11, 11), 'Narodowe Święto Niepodległości')]
    if y >= 2025: out.append((dt.date(y, 12, 24), 'Wigilia Bożego Narodzenia'))
    out += [(dt.date(y, 12, 25), 'Boże Narodzenie (pierwszy dzień)'), (dt.date(y, 12, 26), 'Boże Narodzenie (drugi dzień)')]
    extra = {'Popielec (dzień roboczy)': e - D(46), 'Tłusty czwartek (dzień roboczy)': e - D(52)}
    return sorted(out), extra


def special(text):
    """'today' / ('holiday', rok, nazwa albo None) / None"""
    t = ' '.join(text.strip().split())
    if TODAY_RX.match(t): return ('today',)
    f = t.lower()
    places=re.findall(r'\b(?:w|in)\s+([^\W\d_]+)',fold(t))
    if any(place not in ('polsce','poland','roku','tym') for place in places):return None
    nominal=bool(re.fullmatch(r'(?:lista\s+)?(?:dni\s+(?:swiateczne|wolne)|swieta)(?:\s+(?:ustawowe|panstwowe))?(?:\s+w\s+polsce)?(?:\s+(?:w\s+)?\d{4}(?:\s+(?:roku|r))?)?[.!? ]*',fold(t)))
    name = next((v for k, v in HOLIDAY_NAMES.items() if k in f), None)
    years = [int(x) for x in re.findall(r'(?<!\d)(\d{4})(?!\d)', t) if 1583 <= int(x) <= 4099]
    asks = re.search(r'\b(kiedy|kt[oó]rego|jaka|jakie|jaki|daty?|podaj|lista|wypada|when|which|list)\b|dni\s+wolne|wolne\s+od\s+pracy', f) or t.endswith('?') or (years and len(t.split()) <= 6)  # krótkie „święta w 2026” też jest pytaniem
    asks = asks or nominal
    if len(set(years))>1:return None
    if len(t) > 120 or re.search(r'(?<=\w\w)[.!](?=\s+\S)', t): return None
    if name and asks: return ('holiday', years[0] if years else dt.date.today().year, name)
    if HOLIDAYS_RX.search(t) and asks and re.search(r'polsk|w polsce|poland|wolne|ustawow|pa[nń]stwow|\d{4}|mamy|jakie', f):
        return ('holiday', years[0] if years else dt.date.today().year, None)
    return None


def answer_special(sp, text, language=None):
    pl = language=='pl' if language else not re.match(r'\s*(what|which|when|list|today)', text, re.I)
    if sp[0] == 'today':
        d = dt.date.today(); w = d.weekday(); ok = _zeller(d.year, d.month, d.day) == w
        txt = f'Dziś jest {PL_DAYS[w]}, {d.day} {MONTHS_GEN[d.month - 1]} {d.year} r. ({d.isoformat()}).' if pl else f'Today is {EN_DAYS[w]}, {d.isoformat()}.'
        txt += '\n(Według zegara tego komputera.)' if pl else "\n(According to this computer's clock.)"
        return {'answer': txt, 'value': d.isoformat(), 'state': 'confirmed' if ok else 'uncertain', 'validator': 'zegar komputera + Zeller'}
    _, y, name = sp
    hol, extra = holidays_pl(y)
    ok = easter_meeus(y) == easter_gauss(y)  # dwie niezależne metody liczenia Wielkanocy
    fmt_d = lambda d: f'{d.day} {MONTHS_GEN[d.month - 1]} ({PL_DAYS[d.weekday()]})'
    if name:
        rows = [(d, n) for d, n in hol if n == name] or [(d, n) for n, d in extra.items() if n == name]
        if not rows: return {'answer': f'Nie znam święta „{name}”.', 'state': 'uncertain'}
        d, n = rows[0]
        txt = f'{n} w {y} r.: {fmt_d(d)} — {d.isoformat()}.'
    else:
        txt = f'Święta ustawowo wolne od pracy w Polsce w {y} r.:\n' + '\n'.join(f'  {fmt_d(d)} — {n}' for d, n in hol)
        txt += '\nUstawa wymienia również niedziele; nie są tu wypisane osobno.'
    txt += f'\nWielkanoc policzona dwiema niezależnymi metodami (Meeus, Gauss): {"zgodne" if ok else "NIEZGODNE"}. Stan prawny wg ustawy o dniach wolnych od pracy (Wigilia wolna od 2025).'
    if not pl:
        names=['New Year','Epiphany','Easter Sunday','Easter Monday','Labour Day','Constitution Day','Pentecost','Corpus Christi','Assumption of Mary',"All Saints' Day",'Independence Day','Christmas Eve','Christmas Day','Second Day of Christmas']
        translated={label:names[index if y>=2025 or index<11 else index+1] for index,(_,label) in enumerate(hol)}
        if name:
            selected=[(d,n) for d,n in hol if n==name]
            if selected:txt='\n'.join(f"{translated[n]}: {d.isoformat()} ({EN_DAYS[d.weekday()]})." for d,n in selected)
            elif name in extra:
                english={'Popielec (dzień roboczy)':'Ash Wednesday (working day)','Tłusty czwartek (dzień roboczy)':'Fat Thursday (working day)'}
                d=extra[name];txt=f'{english[name]}: {d.isoformat()} ({EN_DAYS[d.weekday()]}).'
        else:txt=f'Statutory public holidays in Poland in {y}:\n'+'\n'.join(f'{d.isoformat()} ({EN_DAYS[d.weekday()]}) — {translated[n]}' for d,n in hol)+'\nSundays are also listed in the act and are not itemised here.'
    source={'url':'https://api.sejm.gov.pl/eli/acts/DU/2025/296/text.pdf','title':'Ustawa o dniach wolnych od pracy, tekst jednolity 2025','checked_at':'2026-10-28'}
    return {'answer': txt, 'state': 'confirmed' if ok else 'uncertain', 'value': y, 'validator': 'Meeus + Gauss', 'answer_language':'pl' if pl else 'en','sources':[source],'holidays':[{'date':d.isoformat(),'name':n} for d,n in hol]}


MONTHS_GEN = ['stycznia', 'lutego', 'marca', 'kwietnia', 'maja', 'czerwca', 'lipca', 'sierpnia', 'września', 'października', 'listopada', 'grudnia']


def looks_like(text):
    if special(text): return True
    # tylko z prawdziwą datą kalendarzową (samo „ile dni” to zwykłe zadanie tekstowe)
    return bool(TRIGGER.search(text)) and any(not isinstance(d, dt.date) or g != 'dziś' and not re.fullmatch(r'(?i)dziś|dzis|dzisiaj|today|teraz|now', g)
                                              for _, d, g in find_dates(text))


def handle(text,language=None):
    sp = special(text)
    return answer_special(sp, text,language=language) if sp else answer(text)
