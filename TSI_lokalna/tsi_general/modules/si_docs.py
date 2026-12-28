"""Moduł pytań do własnych dokumentów SI (TXT, MD, DOCX, PDF; plik albo cały folder).
Odpowiedź jest wycinkiem z dokumentu z cytatem (plik, akapit/strona, zdanie źródłowe).
Potwierdzona tylko, gdy zdanie zawiera wszystkie istotne słowa pytania (po formach podstawowych SJP.PL),
jest jedynym takim zdaniem, a z zdania udało się wyciąć odpowiedź pasującą do rodzaju pytania.
Gdy słowa pytania nie ma w dokumencie — SI mówi, że dokument tego nie zawiera.
Przykład: „Dokument: C:\\dane\\umowa.docx. Ile wynosi okres wypowiedzenia?”"""
import re, math, zipfile, unicodedata
from pathlib import Path

EXT = ('.txt', '.md', '.docx', '.pdf')
# słowa pytające i ogólne (nie muszą wystąpić w zdaniu źródłowym)
GENERIC = set('''ile ilu jaki jaka jakie jakich jakim jak kto kogo komu co czego czym gdzie kiedy czy dlaczego ktory ktora ktore
w we z ze na do od za o po przy dla i a lub oraz sie jest sa byc byl byla bylo zostac wynosic wynosi kosztowac kosztuje miec ma
dlugo dlugi dugo duzo wiele godzina_q ten ta to tego tej
how what where when who whom which why does do did is are was were be been the a an of in on at to for by with much many long
it its this that there has have had cost costs trzeba nalezy musi musza mozna moze need needs must should can'''.split())
TIME_UNITS = r'(?:minut\w*|godzin\w*|dni|dzień|dzien|dnia|tygodn\w*|miesi\w*|lat|lata|rok\w*|seconds?|minutes?|hours?|days?|weeks?|months?|years?)'
MONEY = r'(?:zł|zl|pln|eur|euro|€|\$|usd|dolar\w*|gr)'
NUM = r'(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:[\s\xa0\u202f]\d{3})*(?:[.,]\d+)?)'


def fold(s):
    return ''.join(c for c in unicodedata.normalize('NFD', str(s).lower().replace('ł', 'l')) if not unicodedata.combining(c))


def words(text):
    return re.findall(r'[^\W\d_]+', text)


def lemma_sets(text):
    try:
        from si_lexicon import analyze
        return [({fold(t['word'])} | {fold(l) for l in t['lemmas']}, t['word']) for t in analyze(text)['tokens'] if re.search(r'[^\W\d_]', t['word'])]
    except Exception:
        return [({fold(w)}, w) for w in words(text)]


def same(a, b):
    if a == b: return True
    n = 0
    for x, y in zip(a, b):
        if x != y: break
        n += 1
    return n >= 4 and n >= .75 * min(len(a), len(b))


def match(qset, sset):
    return any(same(a, b) for a in qset for b in sset)


def load(path):
    """lista (cytat, tekst akapitu)"""
    p = Path(path); suf = p.suffix.lower(); out = []
    if suf == '.docx':
        xml = zipfile.ZipFile(p).read('word/document.xml').decode('utf-8')
        for i, para in enumerate(re.findall(r'<w:p[ >].*?</w:p>', xml, re.S), 1):
            t = ''.join(re.findall(r'<w:t[^>]*>([^<]*)</w:t>', para))
            t = t.replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>').replace('&quot;', '"').replace('&apos;', "'")
            if t.strip(): out.append((f'{p.name}, akapit {len(out) + 1}', t.strip()))
    elif suf == '.pdf':
        try: from pypdf import PdfReader
        except ImportError: raise ValueError('Do plików PDF potrzebny jest pakiet pypdf (pip install pypdf).')
        for i, page in enumerate(PdfReader(str(p)).pages, 1):
            for para in re.split(r'\n\s*\n', page.extract_text() or ''):
                if para.strip(): out.append((f'{p.name}, strona {i}', ' '.join(para.split())))
    else:
        raw = p.read_bytes()
        for enc in ('utf-8-sig', 'cp1250', 'latin-1'):
            try: text = raw.decode(enc); break
            except UnicodeDecodeError: continue
        n = 0
        for para in re.split(r'\n', text):
            para = para.strip().lstrip('#').strip()
            if para: n += 1; out.append((f'{p.name}, akapit {n}', para))
    return out


def sentences(paragraphs):
    out = []
    for cite, para in paragraphs:
        for s in re.split(r'(?<=[.!?])\s+(?=[A-ZĄĆĘŁŃÓŚŹŻ])', para):
            if s.strip(): out.append((cite, s.strip()))
    return out


def kind(q):
    f = fold(q)
    if re.search(r'\b(w jakich godzinach|o ktorej|godziny otwarcia|opening hours|what time|which hours)\b', f): return 'hours'
    if re.search(r'^\s*(czy|is|are|does|did|can|was|were|has|have)\b', f): return 'yesno'
    if re.search(r'\b(do ktorego|do kiedy|until when|by when|deadline|termin\w*|nie pozniej niz)\b', f): return 'deadline'
    if re.search(r'\b(kto|komu|kogo|who|whom)\b', f): return 'who'
    if re.search(r'\b(gdzie|where)\b', f): return 'where'
    if re.search(r'\b(kiedy|when)\b', f): return 'when'
    if re.search(r'\b(jak dlugo|na jak dlugo|w ciagu ilu|ile (dni|godzin|miesiecy|lat|tygodni|minut)|how long)\b', f): return 'duration'
    if re.search(r'\b(ile|ilu|jaki jest|jaka jest|jakie sa|wynosi|kosztuje|how much|how many|what is the)\b', f): return 'amount'
    return 'sentence'


def extract(k, sent, hit_pos, q):
    """wycinek odpowiedzi z zdania; hit_pos = pozycje znaków dopasowanych słów pytania"""
    def nearest(pattern):
        cands = [(m.start(), m.group(0)) for m in re.finditer(pattern, sent, re.I)]
        if not cands: return None
        return min(cands, key=lambda c: min(abs(c[0] - h) for h in hit_pos))[1].strip(' ,.')
    if k == 'hours':
        return nearest(r'\d{1,2}[:.]\d{2}\s*[–—-]\s*\d{1,2}[:.]\d{2}') or nearest(r'od\s+\d{1,2}[:.]?\d{0,2}\s+do\s+\d{1,2}[:.]?\d{0,2}')
    if k == 'duration':
        return nearest(rf'{NUM}\s+{TIME_UNITS}\b')
    if k == 'amount':
        fq = fold(q); units = re.findall(r'[^\W\d_]+', sent)
        qunit = [u for u in units if re.fullmatch(TIME_UNITS + '|' + MONEY, u, re.I) and match({fold(u)}, set(fold(x) for x in words(q)))]
        if qunit:
            r = nearest(rf'{NUM}\s+{re.escape(qunit[0])}')
            if r: return r
        if re.search(r'\b(kosztuj|cena|oplat|czynsz|kaucj|cost|price|fee|rent|deposit)', fq):
            r = nearest(rf'{NUM}\s*{MONEY}(?!\w)')
            if r: return r
        return nearest(rf'{NUM}(?:\s+(?:[^\W\d_]+))?')
    if k == 'deadline':
        return (nearest(r'\b(?:do|by|until|before|nie później niż)\s+(?:\d{1,2}\.?\s+dnia(?:\s+(?:każdego|kazdego|danego|bieżącego|biezacego|następnego|nastepnego))?(?:\s+[^\W\d_]+)?|\d{4}-\d{2}-\d{2}|\d{1,2}[./]\d{1,2}[./]\d{4}|\d{1,2}\.?\s+[^\W\d_]{3,}(?:\s+\d{4})?|(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}(?:,?\s+\d{4})?)')
        or nearest(rf'\b(?:w ciągu|w ciagu|within)\s+{NUM}\s+{TIME_UNITS}(?:\s+(?:od|from)\s+[^\W\d_]+(?:\s+[^\W\d_]+)?)?'))
    if k == 'yesno':
        return None
    if k == 'when':
        return nearest(r'\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4}|\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}[./]\d{1,2}[./]\d{4}\b|\b\d{1,2}\.?\s+[^\W\d_]+\s+\d{4}|\b(?:in|w)\s+[A-ZĄĆĘŁŃÓŚŹŻa-z]+\s+\d{4}|\b\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\b|\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{4}')
    if k == 'where':
        m = re.search(r'\b(?:in|at|w|we|na)\s+((?:[A-ZĄĆĘŁŃÓŚŹŻ][\w-]+)(?:(?:,\s*|\s+(?:and|i|oraz)\s+)[A-ZĄĆĘŁŃÓŚŹŻ][\w-]+)*)', sent)
        return m.group(1) if m else None
    if k == 'who':
        first = min(hit_pos) if hit_pos else 0
        before = sent[:first].strip(' ,')
        if before and 1 <= len(before.split()) <= 3 and before[0].isupper(): return before
        return None
    return sent


LEARNED = Path(__file__).parent.parent / 'runtime' / 'docs_learning' / 'active.json'        # czytanie angielskich tekstów
LEARNED_PL = Path(__file__).parent.parent / 'runtime' / 'docs_learning' / 'active_pl.json'  # czytanie polskich tekstów
_CFG = {}


def is_polish(text):
    return bool(re.search(r'[ąćęłńóśźż]', text, re.I)) or bool(re.search(r'\b(ile|jaki|jaka|jakie|kto|gdzie|czy|kiedy|jak|wynosi|kt[oó]ry)\b', fold(text)))


def learned_cfg(lang='en'):
    """mosty słów, wzorce i reguły czytania, których SI nauczyła się w pętli z Wikipedią — osobno dla każdego języka"""
    if lang not in _CFG:
        try:
            import json, os
            src = os.environ.get('SI_DOCS_CFG_PL' if lang == 'pl' else 'SI_DOCS_CFG') or (LEARNED_PL if lang == 'pl' else LEARNED)
            a = json.loads(Path(src).read_text(encoding='utf-8'))
            _CFG[lang] = {'bridges': {k: set(v) for k, v in a.get('bridges', {}).items()}, 'optional': set(a.get('optional', [])),
                          'title_implied': bool(a.get('title_implied')), 'patterns': a.get('patterns', [])}
        except Exception:
            _CFG[lang] = {'bridges': {}, 'optional': set(), 'title_implied': False, 'patterns': []}
    return _CFG[lang]


def prepare(sents):
    return [lemma_sets(s) for _, s in sents]


def answer(path, question):
    p = Path(path)
    files = sorted(f for f in p.rglob('*') if f.suffix.lower() in EXT) if p.is_dir() else [p]
    if len(files) > 200: raise ValueError(f'W folderze jest {len(files)} dokumentów — wskaż mniejszy folder (do 200 plików).')
    sents = []
    for f in files:
        sents += sentences(load(f))
    if not sents: return {'answer': 'Dokument jest pusty albo nie ma w nim tekstu.', 'state': 'uncertain'}
    title = files[0].stem if len(files) == 1 else None
    return answer_core(sents, prepare(sents), question, [f.name for f in files], title=title)


# wartości, które wzorce otoczenia potrafią wyciąć: data (różne zapisy) albo liczba
VAL_DATE = r'\d{1,2}\.?\s+[^\W\d_]{3,}\s+\d{3,4}|[^\W\d_]{3,}\s+\d{1,2},\s+\d{3,4}|\d{4}-\d\d-\d\d|(?<!\d)\d{3,4}(?!\d)'
_PRX = {}


def pattern_rx(p):
    """wzorzec otoczenia wartości (wyuczony): lewe słowa/znaki, wartość, prawe słowa/znaki"""
    k = (tuple(p['left']), tuple(p['right']), p['type'])
    if k not in _PRX:
        side = lambda toks: r'\s*'.join((r'(?<!\w)' if re.match(r'\w', t) else '') + re.escape(t) for t in toks)
        val = VAL_DATE if p['type'] == 't' else NUM
        rx = (side(p['left']) + r'\s*' if p['left'] else '') + f'(?P<v>{val})' + (r'\s*' + side(p['right']) if p['right'] else '')
        _PRX[k] = re.compile(rx, re.I)
    return _PRX[k]


def by_pattern(sents, question, cfg):
    """odpowiedź z wyuczonego wzorca otoczenia: tylko gdy wzorzec daje dokładnie jedną wartość w swoim zakresie"""
    fq = {fold(w) for w in words(question)}
    for p in cfg.get('patterns', []):
        if not set(p['trig']) <= fq: continue
        scope = sents[:2] if p.get('scope') == 'lead' else sents
        found = [(c, t, m.group('v')) for c, t in scope for m in pattern_rx(p).finditer(t)]
        if not found: continue
        if len({re.sub(r'\W', '', v.lower()) for _, _, v in found}) == 1:
            c, t, v = found[0]
            return {'answer': f'{v}\nŹródło: {c}: „{t}”', 'state': 'confirmed', 'span': v, 'citation': c, 'sentence': t, 'coverage': 1.0,
                    'kind': 'pattern', 'pattern': ' '.join(p['left']) + ' [' + ('DATA' if p['type'] == 't' else 'LICZBA') + '] ' + ' '.join(p['right'])}
    return None


def answer_core(sents, s_lem, question, file_names=(), title=None, cfg=None, language=None):
    cfg = learned_cfg('pl' if is_polish(question) else 'en') if cfg is None else cfg
    if cfg.get('patterns'):
        r = by_pattern(sents, question, cfg)
        if r: return r
    q_all = lemma_sets(question)
    implied = {fold(w) for w in words(title or '')} if cfg.get('title_implied') else set()
    def expand(qs): return qs | set().union(*[cfg['bridges'].get(l, set()) for l in qs]) if cfg.get('bridges') else qs
    q_tokens = [(expand(qs), w) for qs, w in q_all if not (qs & GENERIC or qs & cfg.get('optional', set()) or (implied and fold(w) in implied))]
    if not q_tokens and implied:  # nazwa hasła wraca, gdy bez niej pytanie nie ma słów
        q_tokens = [(expand(qs), w) for qs, w in q_all if not (qs & GENERIC or qs & cfg.get('optional', set()))]
    if not q_tokens: return {'answer': 'Doprecyzuj pytanie — nie ma w nim słów do wyszukania.', 'state': 'uncertain'}
    N = len(sents)
    df = [sum(any(match(qs, ss) for ss, _ in L) for L in s_lem) for qs, _ in q_tokens]
    missing = [w for (qs, w), d in zip(q_tokens, df) if d == 0]
    idf = [math.log((N + 1) / (d + .5)) for d in df]
    scored = []
    for i, L in enumerate(s_lem):
        hits = [j for j, (qs, _) in enumerate(q_tokens) if any(match(qs, ss) for ss, _ in L)]
        extra = sum(any(match(qs, ss) for ss, _ in L) for qs, _ in q_all)  # dogrywka: także słowa ogólne pytania
        scored.append((round(sum(idf[j] for j in hits) / sum(idf), 6), extra, i))
    scored.sort(reverse=True)
    cov, nh, best = scored[0]
    pl = bool(re.search(r'[ąćęłńóśźż]', question)) or bool(re.search(r'\b(ile|jaki|jaka|kto|gdzie|czy|kiedy|jak)\b', fold(question)))
    if language in ('pl','en'):pl = language == 'pl'
    if cov < .5 or (missing and cov < 1):
        what = ', '.join(missing) if missing else question.strip()
        return {'answer': (f'Nie znalazłem w dokumencie informacji o: {what}.' if pl else f'The document does not mention: {what}.'),
                'state': 'not_found', 'missing': missing, 'files': list(file_names)}
    cite, sent = sents[best]
    hit_pos = []
    for qs, _ in q_tokens:
        for ss, w in s_lem[best]:
            if match(qs, ss):
                m = re.search(re.escape(w), sent, re.I)
                if m: hit_pos.append(m.start())
    hit_pos = hit_pos or [0]
    if not pl: cite = cite.replace(', akapit ', ', paragraph ').replace(', strona ', ', page ')
    k = kind(question); span = extract(k, sent, hit_pos, question)
    unique = len(scored) == 1 or scored[1][:2] < scored[0][:2]
    ok = cov == 1 and unique and span is not None and not missing
    head = span if span else sent
    src = (f'Źródło: {cite}: „{sent}”' if pl else f'Source: {cite}: "{sent}"')
    note = '' if ok else ('\nDo potwierdzenia: ' if pl else '\nNeeds checking: ') + (
        ('zdanie nie zawiera wszystkich słów pytania' if pl else 'the sentence does not contain every question word') if cov < 1 else
        ('kilka zdań pasuje podobnie' if pl else 'several sentences match equally') if not unique else
        ('to pytanie tak/nie — odpowiedź oceń na podstawie zdania' if pl else 'yes/no question — judge from the quoted sentence') if k == 'yesno' else
        ('nie umiem wyciąć samej odpowiedzi, podaję zdanie' if pl else 'could not cut out the exact answer, quoting the sentence'))
    if not unique:
        alt = [sents[i] for c, e, i in scored[1:4] if (c, e) == scored[0][:2]]
        note += ''.join(f'\n  {"inne" if pl else "other"}: {c}: „{t}”' for c, t in alt)
    return {'answer': f'{head}\n{src}{note}', 'state': 'confirmed' if ok else 'uncertain', 'span': span, 'citation': cite,
            'sentence': sent, 'coverage': round(cov, 3), 'kind': k}


PATH_RE = re.compile(r'["“]([A-Za-z]:\\[^"”\n]+|/[^"”\n]+)["”]'
                     r'|([A-Za-z]:\\[^"”\n]*?(?:\.(?:txt|md|docx|pdf)|\\)|/[^"”\n ]+?(?:\.(?:txt|md|docx|pdf)|/))(?=[\s.,;:]|$)', re.I)
PREFIX_RE = re.compile(r'^\s*(dokument|dokumenty|folder|plik|document|documents|file)\s*:', re.I)


def looks_like(text):
    m = PATH_RE.search(text)
    if not m: return False
    p = m.group(1) or m.group(2)
    return bool(PREFIX_RE.match(text)) or bool(re.search(r'\.(txt|md|docx|pdf)$', p, re.I))


def handle(text):
    m = PATH_RE.search(text)
    path = m.group(1) or m.group(2)
    if len(path) > 3: path = path.rstrip('\\/')
    q = (text[:m.start()] + ' ' + text[m.end():]).strip(' .:;,')
    q = PREFIX_RE.sub('', q).strip(' .:;,')
    if not Path(path).exists(): return {'answer': f'Nie znajduję pliku ani folderu: {path}', 'state': 'uncertain'}
    if not q: return {'answer': 'Podaj pytanie do dokumentu.', 'state': 'uncertain'}
    try: return answer(path, q)
    except ValueError as e: return {'answer': str(e), 'state': 'uncertain'}
