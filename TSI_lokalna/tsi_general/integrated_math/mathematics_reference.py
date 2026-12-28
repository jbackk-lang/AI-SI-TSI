"""Shared Polish mathematical reference for TSI chat and the validator."""
from functools import lru_cache
import json
from pathlib import Path
import re
from fractions import Fraction
import subprocess
import sys
import unicodedata

QUESTION = re.compile(r"^(co to jest|czym jest|co oznacza|wyjaśnij(?: pojęcie)?|podaj przykład(?: dla)?|przykład)\s+(.+)$", re.I)
ALIASES = {
    "baza przestrzeni": "baza przestrzeni wektorowej",
    "svd": "rozkład svd",
    "całka riemanna": "całka oznaczona",
    "twierdzenie newtona-leibniza": "twierdzenie newtona–leibniza",
    "macierz hessego": "hesjan",
    "ciąg cauchyego": "ciąg cauchy'ego",
    "miara lebesguea": "miara lebesgue'a",
    "całka lebesguea": "całka lebesgue'a",
    "mnożniki lagrangea": "mnożniki lagrange'a",
}


def normalize(value):
    return " ".join(unicodedata.normalize("NFC", value).casefold().replace("’", "'").split())


@lru_cache(maxsize=4)
def index(root):
    path = root / "data/matematyka-studia.json"
    if not path.is_file():
        return {}
    return {normalize(row["term"]):row for row in json.loads(path.read_text(encoding="utf-8"))}


EIGENVALUES = re.compile(r"^(?:wyznacz|oblicz|podaj|znajdź)\s+(?:wartości własne|wartość własną)\s+(?:tej\s+)?macierzy\b", re.I)
MATRIX = re.compile(r"\[\s*\[[^\[\]]*\](?:\s*,\s*\[[^\[\]]*\])*\s*\]")


def eigenvalues(text):
    if not EIGENVALUES.match(text.strip()):
        return None
    source = MATRIX.search(text)
    def clarification(message):
        return {"status":"needs_clarification","answer":message,"answer_language":"pl"}
    if source is None or len(source[0])>600:
        return clarification("Wklej macierz kwadratową, na przykład [[4,1],[2,3]].")
    from decimal import Decimal
    try:
        rows=json.loads(source[0],parse_float=Decimal)
    except ValueError:
        return clarification("Wpisz liczby w wierszach macierzy, na przykład [[4,1],[2,3]].")
    size=len(rows)
    if not 1<=size<=4 or any(len(row)!=size for row in rows):
        return clarification("Podaj macierz kwadratową od 1 × 1 do 4 × 4.")
    if any(type(v) not in (int,Decimal) or not -1000000<=v<=1000000
           or isinstance(v,Decimal) and v.as_tuple().exponent < -8 for row in rows for v in row):
        return clarification("Podaj liczby całkowite lub dziesiętne do ośmiu miejsc po przecinku.")
    import sympy as sp
    matrix=sp.Matrix([[sp.Rational(str(value)) for value in row] for row in rows])
    variable=sp.Symbol("λ")
    polynomial=matrix.charpoly(variable).as_expr()
    roots=sp.polys.polytools.all_roots(polynomial,multiple=False,radicals=True)
    result=[{"value":str(value),"multiplicity":count} for value,count in roots]
    def pretty(value):
        return sp.sstr(value).replace("**","^").replace("*","·")
    values=", ".join(pretty(value)+(f" (krotność {count})" if count>1 else "") for value,count in roots)
    return {"status":"math_eigenvalues","answer_language":"pl","answer_method":"characteristic_polynomial",
            "answer":f"Liczę wyznacznik det(λI − A). Wielomian charakterystyczny to {pretty(polynomial)}. Po przyrównaniu go do zera otrzymuję wartości własne: {values}.",
            "characteristic_polynomial":str(polynomial),"eigenvalues":result}


INTEGRAL = re.compile(r"^(?:oblicz|wyznacz|policz|rozwiąż)\s+całkę(?:\s+(oznaczoną|nieoznaczoną))?\b\s*(.*)$", re.I | re.S)
BOUNDS = re.compile(r"^od\s+(.+?)\s+do\s+(.+?)\s+z\s+(.+)$", re.I | re.S)


def integral(root, text):
    match = INTEGRAL.fullmatch(text.strip())
    if match is None:
        return None
    def clarification(message):
        return {"status":"needs_clarification","answer":message,"answer_language":"pl"}
    form, body = match.groups()
    body = re.split(r"(?i)\s*[.!?]\s*(?:pokaż obliczenia|uzasadnij|wyjaśnij)\b", body, maxsplit=1)[0].rstrip("?.! ")
    bounds = BOUNDS.fullmatch(body)
    if form and form.casefold()=="oznaczoną" and not bounds:
        return clarification("Podaj obie granice, np. „Oblicz całkę od 0 do 2 z x² dx”.")
    if form and form.casefold()=="nieoznaczoną" and bounds:
        return clarification("Podałeś granice całkowania. Chodzi o całkę oznaczoną czy o funkcję pierwotną?")
    params={"task":"integral","mode":"indefinite"}
    if bounds:
        lower,upper,body=bounds.groups()
        params.update(mode="definite",lower=lower.strip(),upper=upper.strip())
    else:
        body=re.sub(r"^z\s+","",body,flags=re.I)
    expr=re.sub(r"\s*d\s*x\s*$","",body,flags=re.I).strip()
    if not expr or not re.search(r"[0-9x]|\b(?:pi|e)\b",expr,re.I):
        return clarification("Podaj funkcję zmiennej x, np. „Oblicz całkę z x² dx”.")
    params["expression"]=expr
    request={"schema":"tsi.math/1","operation":"academic","params":params}
    try:
        process=subprocess.run([sys.executable,"-X","utf8","-B",str(root/"worker.py")],
                               input=json.dumps(request),capture_output=True,text=True,encoding="utf-8",timeout=30)
        response=json.loads(process.stdout)
    except (OSError,ValueError,subprocess.TimeoutExpired):
        return clarification("Nie udało się obliczyć całki w przewidzianym czasie. Sprawdź lub uprość zapis.")
    if response.get("error"):
        return clarification(response["error"])
    solved=response["result"]
    if solved["status"]!="ok":
        return dict(status="math_integral_"+solved["status"],answer=solved.get("reason") or "Nie potwierdziłem wyniku całkowania.",
                    answer_language="pl",integral=solved)
    if bounds:
        a,b=solved["interval"]
        steps=solved.get("evaluation")
        if steps:
            primitive,lower_value,upper_value=(steps[key].replace("**","^") for key in ("primitive","lower_value","upper_value"))
            text=(f"Funkcja pierwotna dla {expr} to F(x) = {primitive}.\n"
                  f"Podstawiam granice: F({b}) − F({a}) = ({upper_value}) − ({lower_value}) = {solved['result']}.")
        else:
            text=f"Całka oznaczona z {expr} od {a} do {b} wynosi {solved['result']}. Sprawdziłem ciągłość funkcji na przedziale całkowania."
    else:
        text=f"Całka nieoznaczona z {expr} to {solved['result']}. Sprawdziłem wynik przez różniczkowanie funkcji pierwotnej."
        if solved.get("domain") and solved["domain"] != "Reals":
            text += f" Dziedzina: {solved['domain']}. Stałą C wybiera się osobno na każdym przedziale dziedziny."
    return dict(status="math_integral",answer=text,answer_language="pl",answer_method="symbolic_integration",integral=solved)


CRITICAL = re.compile(r"^(?:znajdź|wyznacz|oblicz|zbadaj)\s+(?:punkty krytyczne|ekstrema)\s+funkcji\s+(?:f\s*\(\s*x\s*,\s*y\s*\)\s*=\s*)?(.+)$", re.I | re.S)


def critical_points(root, text):
    match=CRITICAL.fullmatch(text.strip())
    if not match:
        return None
    expr=re.sub(r"(?is)\s+i określ ich typ(?:[.!?].*)?$","",match[1])
    expr=re.split(r"(?i)[.!?]\s*(?:uzasadnij|pokaż obliczenia|wyjaśnij)\b",expr,maxsplit=1)[0].rstrip("?.! ")
    request={"schema":"tsi.math/1","operation":"academic","params":{"task":"critical_points","expression":expr}}
    try:
        process=subprocess.run([sys.executable,"-X","utf8","-B",str(root/"worker.py")],
                               input=json.dumps(request),capture_output=True,text=True,encoding="utf-8",timeout=30)
        response=json.loads(process.stdout)
    except (OSError,ValueError,subprocess.TimeoutExpired):
        return dict(status="needs_clarification",answer="Nie udało się zbadać funkcji. Sprawdź jej zapis.",answer_language="pl")
    if response.get("error"):
        return dict(status="needs_clarification",answer=response["error"],answer_language="pl")
    info=response["result"]
    if info["status"]!="ok":
        return dict(status="math_critical_unsupported",answer=info["reason"],answer_language="pl")
    classification=info["classification"]
    first=f"Zeruję gradient ({', '.join(info['gradient'])})."
    if classification=="no_critical_points":
        answer=first+" Układ nie ma rozwiązania, więc funkcja nie ma punktów krytycznych."
    elif classification=="isolated_nonlinear":
        labels = {"saddle":"punkt siodłowy","minimum":"minimum lokalne","maximum":"maksimum lokalne",
                  "undetermined":"typ nierozstrzygnięty przez test drugich pochodnych"}
        lines = [first]
        for item in info["critical_set"]:
            point = ", ".join(item["point"])
            lines.append(f"({point}): {labels[item['classification']]}, wartość {item['value']}. "
                         f"Wyznacznik hesjanu {item['determinant']}, fₓₓ = {item['hessian_xx']}.")
        if not info["critical_set"]:
            lines.append("Układ nie ma rzeczywistych rozwiązań.")
        answer = "\n".join(lines)
    elif classification=="constant":
        answer=first+" Funkcja jest stała. Każdy punkt jest minimum i maksimum globalnym."
    else:
        point=f"({', '.join(info['points'])})"
        qualifier="Współrzędne zbioru punktów krytycznych" if not info["isolated"] else "Punkt krytyczny"
        detail={
            "saddle":"Wyznacznik hesjanu jest ujemny, więc jest to punkt siodłowy.",
            "minimum":"Hesjan jest dodatnio półokreślony, więc otrzymuję minimum globalne.",
            "maximum":"Hesjan jest ujemnie półokreślony, więc otrzymuję maksimum globalne.",
        }[classification]
        answer=f"{first} {qualifier}: {point}. Wyznacznik hesjanu to {info['determinant']}. {detail}"
    return dict(status="math_critical_points",answer=answer,answer_language="pl",
                answer_method="gradient_and_hessian",critical_points=info)


def integral_validation(root, text):
    lines = [line.strip() for line in text.strip().splitlines() if line.strip()]
    if not lines:
        return None
    header = re.fullmatch(
        r"(?:sprawdź(?: rozwiązanie)? całk[ęi]|czy dobrze (?:policzyłem|policzyłam|obliczyłem|obliczyłam) całkę|"
        r"czy moja całka jest dobrze policzona)\s+(.+)",lines[0],re.I)
    if not header and len(lines)>1 and re.fullmatch(
        r"czy dobrze (?:policzyłem|policzyłam|obliczyłem|obliczyłam)(?: tę całkę)?[?:]?",lines[0],re.I
    ):
        header = re.fullmatch(r"całka\s+(.+)",lines[1],re.I)
        if header:
            lines=lines[1:]
    if not header:
        return None
    bounds = BOUNDS.fullmatch(header[1].rstrip(".?: "))
    if not bounds:
        return dict(status="needs_clarification",answer_language="pl",answer=(
            "Zacznij od „Sprawdź rozwiązanie całki od 0 do 2 z x² dx”. "
            "W kolejnych wierszach wpisz F(x) = …, Podstawienie: (…) - (…) i Wynik: …"))
    lower, upper, expression = bounds.groups()
    params = dict(task="validate_integral", lower=lower, upper=upper,
                  expression=re.sub(r"\s+d\s*x$", "", expression,flags=re.I))
    extra_lines = []
    for line in lines[1:]:
        primitive = re.fullmatch(r"F\(x\)\s*=\s*(.+)",line,re.I)
        substitution = re.fullmatch(r"Podstawienie\s*:\s*\((.+)\)\s*[-−]\s*\((.+)\)",line,re.I)
        result = re.fullmatch(r"(?:wynik\s*[:=]\s*|wyszło mi\s+)(.+)",line.rstrip(". "),re.I)
        if primitive and "primitive" not in params:
            params["primitive"] = primitive[1]
        elif substitution and "upper_value" not in params:
            params.update(upper_value=substitution[1],lower_value=substitution[2])
        elif result and "result" not in params:
            params["result"] = result[1]
        else:
            extra_lines.append(line)
    request = dict(schema="tsi.math/1",operation="academic",params=params)
    try:
        process = subprocess.run([sys.executable,"-X","utf8","-B",str(root/"worker.py")],
                                 input=json.dumps(request),capture_output=True,text=True,encoding="utf-8",timeout=30)
        response = json.loads(process.stdout)
    except (OSError,ValueError,subprocess.TimeoutExpired):
        response = {}
    checked = response.get("result") or dict(status="unverified",answer=response.get("error") or "Nie udało się sprawdzić rozwiązania.")
    if checked["status"] == "correct" and extra_lines:
        checked = dict(status="unverified",step="format",answer="Trzy rozpoznane kroki są poprawne. Pozostałe wiersze wymagają doprecyzowania. Podaj po jednym wierszu F(x), Podstawienie i Wynik.")
    return dict(status="math_integral_validation",answer_language="pl",answer=checked["answer"],validation=checked)


FORMULA_ANALYSIS = re.compile(r"^(?:przeanalizuj|zbadaj|sprawdź)\s+(?:wzór|wyrażenie)\s*:?\s+(.+)$", re.I)


def formula_analysis(root, text):
    match = FORMULA_ANALYSIS.fullmatch(text.strip())
    if not match:
        return None
    formula = re.sub(r"^f\s*\(\s*x\s*\)\s*=\s*", "", match[1].rstrip("?.! "), flags=re.I)
    request = dict(schema="tsi.math/1", operation="academic",
                   params=dict(task="formula_analysis", expression=formula))
    try:
        process = subprocess.run([sys.executable, "-X", "utf8", "-B", str(root/"worker.py")],
                                 input=json.dumps(request), capture_output=True, text=True,
                                 encoding="utf-8", timeout=30)
        response = json.loads(process.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        response = dict(error="Analiza wzoru nie zwróciła wyniku w przewidzianym czasie.")
    result = response.get("result", {})
    if response.get("error") or result.get("status") != "ok":
        return dict(status="needs_clarification", answer_language="pl",
                    answer=response.get("error") or result.get("reason") or "Sprawdź zapis wzoru.")
    answer = f"Dziedzina oryginalnego wzoru: {result['domain']}. Postać uproszczona: {result['simplified']}."
    if result["domain_changed"]:
        answer += " Uproszczenie zachowuje wartość tylko w dziedzinie oryginalnego wzoru. Wykluczenia nadal obowiązują."
    zeros = f"Miejsca zerowe: {result['zeros']}." if result['zeros_verified'] else "Nie ustaliłem pełnego zbioru miejsc zerowych."
    answer += f" {zeros} Pochodna na przedziałach różniczkowalności: {result['derivative']}."
    return dict(status="math_formula_analysis", answer_language="pl", answer=answer,
                answer_method="domain_preserving_formula_analysis", formula_analysis=result)


CIRCLE_EXTREMA = re.compile(
    r'^(?:znajdź|wyznacz|oblicz)\s+(maksimum|minimum|ekstrema)\s+funkcji\s+(?:f\(x\s*,\s*y\)\s*=\s*)?(.+?)\s+'
    r'(?:przy warunku|pod warunkiem|na okręgu)\s+x(?:²|\^2|\*\*2)\s*\+\s*y(?:²|\^2|\*\*2)\s*=\s*(.+)$',re.I
)


def circle_extrema(root,text):
    match = CIRCLE_EXTREMA.fullmatch(text.strip().rstrip('?.!'))
    if not match:
        return None
    kind, formula, bound = match.groups()
    request = dict(schema='tsi.math/1', operation='academic',
                   params=dict(task='circle_extrema',expression=formula,radius_squared=bound))
    try:
        process = subprocess.run([sys.executable,'-X','utf8','-B',str(root/'worker.py')],
                                 input=json.dumps(request),capture_output=True,text=True,encoding='utf-8',timeout=30)
        response = json.loads(process.stdout)
    except (OSError,ValueError,subprocess.TimeoutExpired):
        response = dict(error='Nie udało się rozstrzygnąć ekstremum z więzem.')
    result = response.get('result',{})
    if result.get('status') != 'ok':
        return dict(status='needs_clarification',answer_language='pl',
                    answer=response.get('error') or 'Sprawdź zapis funkcji i okręgu.')
    lines=[]
    for name,key in (('Minimum','minimum'),('Maksimum','maximum')):
        if kind.casefold() not in ('ekstrema',key.replace('maximum','maksimum')):
            continue
        item=result[key]
        points='w każdym punkcie okręgu' if item['every_point'] else 'w punktach '+', '.join('('+', '.join(p)+')' for p in item['points'])
        lines.append(f"{name} wynosi {item['value']} {points}.")
    lines.append('Wartości graniczne wynikają z najmniejszej i największej wartości własnej macierzy formy kwadratowej.')
    return dict(status='math_circle_extrema',answer_language='pl',answer='\n'.join(lines),circle_extrema=result)


SERIES_QUESTION = re.compile(
    r'^(?:wyznacz|oblicz|podaj|zbadaj)\s+(?:promień(?: i przedział)? zbieżności|przedział zbieżności|zbieżność)\s+szeregu\s*:?\s*(.+)$',
    re.I,
)
SERIES_FORM = re.compile(
    r'^sum\((?P<alternating>\(-1\)(?:\^|\*\*)n\*)?(?:x|\(x(?P<direct>[+-][0-9]{1,4})\)|'
    r'\((?:x|\(x(?P<scaled>[+-][0-9]{1,4})\))/(?P<radius>[1-9][0-9]{0,3}|\([1-9][0-9]{0,3}/[1-9][0-9]{0,3}\))\))'
    r'(?:\^|\*\*)n(?P<divisor>/n(?:(?:\^|\*\*)(?P<exponent>-?[0-9]{1,2}|\(-?[0-9]{1,2}/[1-9][0-9]?\)))?)?,n=1\.\.(?:infinity|inf|∞)\)$',
    re.I,
)


def power_series(text):
    match = SERIES_QUESTION.fullmatch(text.strip().rstrip('?.!'))
    if not match:
        return None
    source = re.sub(r'\s+', '', match[1]).replace('−','-').replace('²','^2').replace('³','^3')
    series = SERIES_FORM.fullmatch(source)
    if not series:
        return dict(status='needs_clarification',answer_language='pl',
                    answer='Obsługuję szeregi od n = 1 postaci sum((x/R)^n/n^p, n=1..infinity), lub sum(((x-a)/R)^n/n^p, n=1..infinity). Środek a jest całkowity. Wykładnik p może być ułamkiem w nawiasach. Możesz dodać czynnik (-1)^n. R podaj jako dodatnią liczbę całkowitą lub ułamek w nawiasach.')
    radius = Fraction((series['radius'] or '1').strip('()'))
    center = -int(series['direct'] or series['scaled'] or 0)
    exponent = Fraction(series['exponent'].strip('()')) if series['exponent'] is not None else Fraction(bool(series['divisor']))
    alternating = bool(series['alternating'])
    lower, upper = center-radius, center+radius
    def endpoint(is_alternating):
        if exponent > 1:
            return True, 'szereg jest zbieżny bezwzględnie, bo p > 1'
        if is_alternating and exponent > 0:
            return True, 'szereg naprzemienny jest zbieżny warunkowo z kryterium Leibniza'
        if exponent <= 0:
            return False, 'wyrazy nie dążą do zera, więc szereg jest rozbieżny'
        return False, 'szereg 1/n^p jest rozbieżny, bo p ≤ 1'
    left_ok, left = endpoint(not alternating)
    right_ok, right = endpoint(alternating)
    interval = ('[' if left_ok else '(')+f'{lower}, {upper}'+(']' if right_ok else ')')
    distance = f'|x − ({center})|' if center else '|x|'
    answer = (f'Środek x₀ = {center}. Promień zbieżności R = {radius}. Przedział zbieżności {interval}.\n'
              f'Dla {distance} < {radius} szereg jest zbieżny bezwzględnie, a dla {distance} > {radius} jest rozbieżny.\n'
              f'Dla x = {lower} {left}. Dla x = {upper} {right}.')
    return dict(status='math_power_series',answer_language='pl',answer=answer,
                power_series=dict(center=center,radius=radius.numerator if radius.denominator==1 else str(radius),
                                  interval=interval,exponent=exponent.numerator if exponent.denominator==1 else str(exponent),
                                  alternating=alternating,left_converges=left_ok,right_converges=right_ok))


TAYLOR = re.compile(
    r'^(?:wyznacz|podaj|oblicz)\s+wielomian (?:Taylora|Maclaurina)\s+stopnia\s+(\d{1,2})\s+'
    r'(?:dla|funkcji)\s+((?:exp|sin|cos)\(x\)|(?:log|ln)\(1\s*\+\s*x\))(?:\s+w\s+(?:punkcie\s+)?0)?'
    r'\s+i oszacuj błąd dla\s*\|x\|\s*(?:<=|≤)\s*([0-9]+(?:/[1-9][0-9]*)?)$',
    re.I,
)


SHIFTED_LOG_TAYLOR = re.compile(
    r'^(?:wyznacz|podaj|oblicz)\s+wielomian Taylora\s+stopnia\s+(\d{1,2})\s+'
    r'(?:dla|funkcji)\s+(?:log|ln)\(1\s*\+\s*x\)\s+w\s+punkcie\s+'
    r'(-?[0-9]{1,4}(?:/[1-9][0-9]{0,3})?)\s+i oszacuj błąd dla\s*'
    r'\|x\s*-\s*(\(-?[0-9]{1,4}(?:/[1-9][0-9]{0,3})?\)|-?[0-9]{1,4}(?:/[1-9][0-9]{0,3})?)\|\s*(?:<=|≤)\s*'
    r'([0-9]{1,4}(?:/[1-9][0-9]{0,3})?)$',
    re.I,
)


def logarithm_remainder(degree, center, distance):
    ratio = distance / (1 + center)
    lagrange = (ratio / (1 - ratio)) ** (degree + 1) / (degree + 1)
    geometric = ratio ** (degree + 1) / ((degree + 1) * (1 - ratio))
    return lagrange, geometric


def logarithm_bounds_text(lagrange, geometric):
    return (f'Reszta Lagrange’a daje granicę {lagrange}. '
            f'Ogon szeregu ograniczam szeregiem geometrycznym, otrzymując {geometric}. '
            f'Na całym przedziale |f(x) − P(x)| ≤ {min(lagrange, geometric)}.')


def shifted_log_taylor(text):
    match = SHIFTED_LOG_TAYLOR.fullmatch(text.strip().replace('−','-').rstrip('?.!'))
    if not match:
        return None
    degree = int(match[1])
    center, window_center, distance = map(Fraction, (value.strip('()') for value in match.groups()[1:]))
    lower, upper = center-distance, center+distance
    if center != window_center or not 0 < distance or degree > 20 or lower <= -1:
        return dict(status='needs_clarification', answer_language='pl',
                    answer='Podaj stopień od 0 do 20 oraz dodatni promień wokół tego samego środka. Cały przedział musi spełniać x > −1.')
    constant = f'ln({1+center})' if center else '0'
    shift = f'(x − ({center}))'
    coefficients = [constant]
    terms = [constant]
    for k in range(1,degree+1):
        coefficient = Fraction((-1)**(k-1),k)/(1+center)**k
        coefficients.append(str(coefficient))
        sign = ' + ' if coefficient > 0 else ' − '
        terms.append(f'{sign}{abs(coefficient)}·{shift}' + (f'^{k}' if k>1 else ''))
    lagrange, geometric = logarithm_remainder(degree, center, distance)
    polynomial = ''.join(terms)
    answer = (f'Wielomian Taylora wokół x₀ = {center}: {polynomial}.\n'
              f'Przedział [{lower}, {upper}] leży w dziedzinie x > −1. '
              f'Największy moduł pochodnej rzędu {degree+1} występuje na lewym końcu. '
              + logarithm_bounds_text(lagrange, geometric))
    return dict(status='math_taylor',answer_language='pl',answer=answer,
                taylor=dict(function='ln',degree=degree,center=str(center),distance=str(distance),
                            interval=[str(lower),str(upper)],polynomial=polynomial,
                            coefficients=coefficients,error_bound=str(min(lagrange, geometric)),
                            lagrange_bound=str(lagrange),series_bound=str(geometric)))


def taylor(text):
    match = TAYLOR.fullmatch(text.strip().rstrip('?.!'))
    if not match:
        return None
    from math import factorial

    degree, formula, distance = int(match[1]), match[2].lower(), Fraction(match[3])
    name = formula.split('(',1)[0]
    logarithm = name in ('log','ln')
    if logarithm and distance >= 1:
        return dict(status='needs_clarification',answer_language='pl',
                    answer='Dla ln(1+x) wybierz dodatnie ograniczenie |x| mniejsze od 1. Przedział symetryczny z końcem x = −1 zawiera punkt spoza dziedziny.')
    if degree > 20 or not 0 < distance <= 1:
        return dict(status='needs_clarification',answer_language='pl',
                    answer='Podaj stopień od 0 do 20 i dodatnie ograniczenie |x| nie większe niż 1.')
    # The nth derivatives at zero repeat every four orders for sine and cosine.
    cycle = {'exp':(1,1,1,1),'sin':(0,1,0,-1),'cos':(1,0,-1,0)}.get(name)
    terms = []
    coefficients = []
    for power in range(degree+1):
        if logarithm:
            coefficient = Fraction((-1)**(power-1), power) if power else Fraction(0)
        else:
            coefficient = Fraction(cycle[power%4], factorial(power))
        coefficients.append(str(coefficient))
        if not coefficient:
            continue
        variable = '' if power==0 else 'x' if power==1 else f'x^{power}'
        factor = str(abs(coefficient)) if abs(coefficient)!=1 or not variable else ''
        sign = '-' if coefficient<0 else '+' if terms else ''
        terms.append(sign+factor+('*' if factor and variable else '')+variable)
    polynomial = ''.join(terms) or '0'
    bound_m = 3 if name=='exp' else 1
    if logarithm:
        bound_m = Fraction(factorial(degree),1) / (1-distance)**(degree+1)
    error = bound_m*distance**(degree+1)/factorial(degree+1)
    justification = ('Pochodne exp(x) na tym przedziale są ograniczone przez e < 3.'
                     if name=='exp' else 'Pochodne sin i cos mają wartość bezwzględną co najwyżej 1.')
    if logarithm:
        justification = (f'Dziedzina ln(1+x) to x > −1. Na tym przedziale symetrycznym '
                         f'pochodna rzędu {degree+1} ma moduł co najwyżej {bound_m}.')
    answer = f'Wielomian Maclaurina do stopnia {degree}: {polynomial}.\n{justification} '
    bounds = {}
    if logarithm:
        lagrange, geometric = logarithm_remainder(degree, Fraction(0), distance)
        error = min(lagrange, geometric)
        bounds = dict(lagrange_bound=str(lagrange), series_bound=str(geometric))
        answer += logarithm_bounds_text(lagrange, geometric)
    else:
        answer += f'Z reszty Lagrange’a wynika |f(x) − P(x)| ≤ {error} dla |x| ≤ {distance}.'
    return dict(status='math_taylor',answer_language='pl',answer=answer,
                taylor=dict(function=name,degree=degree,polynomial=polynomial,coefficients=coefficients,
                            distance=str(distance),error_bound=str(error),derivative_bound=bound_m if isinstance(bound_m,int) else str(bound_m), **bounds))


TAYLOR_DEGREE = re.compile(
    r'^(?:wyznacz|dobierz|podaj)\s+(?:najmniejszy|minimalny)\s+stopień wielomianu Taylora\s+'
    r'dla\s+(?:ln|log)\(1\s*\+\s*x\)\s+w punkcie\s+(-?[0-9]{1,4}(?:/[1-9][0-9]{0,3})?)\s+'
    r'dla promienia\s+([0-9]{1,4}(?:/[1-9][0-9]{0,3})?)\s+'
    r'i błędu\s*(?:≤|<=)\s*([0-9]{1,8}(?:/[1-9][0-9]{0,7})?)$',
    re.I,
)


def logarithm_error_interval(degree, center, radius, terms=32):
    ratio = radius / (1 + center)
    # The maximum absolute error occurs at the left endpoint, where all tail terms have the same sign.
    end = degree + terms + 1
    lower = sum((ratio**k / k for k in range(degree+1, end)), Fraction(0))
    upper = lower + ratio**end / (end * (1-ratio))
    return lower, upper


def taylor_degree(text):
    match = TAYLOR_DEGREE.fullmatch(text.strip().replace('−','-').rstrip('?.!'))
    if not match:
        return None
    center, radius, tolerance = map(Fraction, match.groups())
    if not 0 < radius < 1+center or tolerance <= 0:
        return dict(status='needs_clarification', answer_language='pl',
                    answer='Wybierz dodatnią tolerancję i dodatni promień. Cały przedział musi leżeć w dziedzinie x > −1.')
    previous = previous_lower = None
    for degree in range(21):
        lower, upper = logarithm_error_interval(degree, center, radius)
        bound = min(upper, *logarithm_remainder(degree, center, radius))
        if bound <= tolerance:
            answer = (f'Najmniejszy stopień spełniający użyte oszacowanie to {degree}. '
                      f'Granica błędu {bound} jest nie większa niż {tolerance}.')
            minimal_proven = degree == 0 or previous_lower > tolerance
            if previous_lower is not None and minimal_proven:
                answer += (f' Dla stopnia {degree-1} suma pierwszych 32 pominiętych wyrazów '
                           f'na lewym końcu już przekracza tolerancję. Każdy niższy stopień ma tam jeszcze większy błąd.')
            elif previous_lower is not None:
                answer += f' Dla stopnia {degree-1} górna granica {previous} przekracza tolerancję. Rzeczywistej minimalności nie potwierdzono.'
            return dict(status='math_taylor_degree',answer_language='pl',answer=answer,
                        taylor_degree=dict(degree=degree,bound=str(bound),tolerance=str(tolerance),
                                           previous_bound=str(previous) if previous is not None else None,
                                           previous_error_lower_bound=str(previous_lower) if previous_lower is not None else None,
                                           error_lower_bound=str(lower),
                                           minimal_proven=minimal_proven))
        previous, previous_lower = bound, lower
    return dict(status='math_taylor_degree_unresolved',answer_language='pl',
                answer=f'Do stopnia 20 nie uzyskałem gwarancji błędu ≤ {tolerance}. Granica dla stopnia 20 wynosi {previous}.')


SIMPSON = re.compile(
    r'^(?:oblicz|oszacuj)\s+całkę\s+metodą Simpsona\s+od\s+'
    r'(-?[0-9]{1,3}(?:/[1-9][0-9]{0,2})?)\s+do\s+(-?[0-9]{1,3}(?:/[1-9][0-9]{0,2})?)'
    r'\s+z\s+x(?:\^|\*\*)([0-9]{1,2})\s*dx\s+(?:dla\s+n\s*=\s*([0-9]{1,3})|z\s+błędem\s*(?:≤|<=)\s*([0-9]{1,8}(?:/[1-9][0-9]{0,7})?))$',
    re.I,
)


def simpson(text):
    match = SIMPSON.fullmatch(text.strip().replace('−','-').rstrip('?.!'))
    if not match:
        return None
    from math import prod
    a, b = map(Fraction, match.groups()[:2])
    power = int(match[3])
    requested_count, raw_tolerance = match.groups()[3:5]
    tolerance = Fraction(raw_tolerance) if raw_tolerance is not None else None
    n = int(requested_count) if requested_count is not None else None
    if a >= b or power > 20 or (n is not None and (not 2 <= n <= 256 or n%2)) or (tolerance is not None and tolerance <= 0):
        return dict(status='needs_clarification',answer_language='pl',
                    answer='Podaj rosnące granice, wykładnik od 0 do 20 i parzyste n od 2 do 256 lub dodatnią tolerancję.')
    maximum_derivative = prod(range(power-3,power+1))*max(abs(a),abs(b))**(power-4) if power>=4 else Fraction(0)
    coefficient = (b-a)**5 * maximum_derivative / 180
    previous = None
    if tolerance is not None:
        n = next((count for count in range(2,257,2) if coefficient/count**4 <= tolerance), None)
        if n is None:
            return dict(status='math_simpson_unresolved',answer_language='pl',
                        answer=f'Do n = 256 oszacowanie Simpsona nie gwarantuje błędu ≤ {tolerance}.')
        if n > 2:
            previous = coefficient/(n-2)**4
    h = (b-a)/n
    weighted = a**power+b**power
    weighted += sum((4 if i%2 else 2)*(a+i*h)**power for i in range(1,n))
    approximation = h*weighted/3
    bound = coefficient/n**4
    answer = (f'Przybliżenie Simpsona dla {n} podprzedziałów to {approximation}. '
              f'Krok h = {h}. Maksimum modułu czwartej pochodnej wynosi {maximum_derivative}. '
              f'Gwarantowana granica błędu bezwzględnego wynosi {bound}.')
    if tolerance is not None:
        answer += f' Najmniejsze parzyste n gwarantowane przez to oszacowanie to {n}.'
        if previous is not None:
            answer += f' Dla n = {n-2} granica {previous} przekracza tolerancję {tolerance}.'
    return dict(status='math_simpson',answer_language='pl',answer=answer,
                simpson=dict(approximation=str(approximation),error_bound=str(bound),subintervals=n,
                             step=str(h),max_fourth_derivative=str(maximum_derivative),
                             tolerance=str(tolerance) if tolerance is not None else None,
                             previous_bound=str(previous) if previous is not None else None))


COMPARE_QUADRATURE = re.compile(
    r'^porównaj metody trapezów i Simpsona dla całki\s+(od\s+.+\s+dla\s+n\s*=\s*[0-9]{1,3})$',
    re.I,
)


QUADRATURE_TOLERANCE = re.compile(
    r'^porównaj metody trapezów i Simpsona dla całki\s+(od\s+.+\s+z błędem\s*(?:≤|<=)\s*[0-9]+(?:/[0-9]+)?)$',
    re.I,
)


def compare_quadrature_tolerance(text):
    match = QUADRATURE_TOLERANCE.fullmatch(text.strip().rstrip('?.!'))
    if not match:
        return None
    command = ('Oblicz całkę metodą Simpsona '+match[1]).replace('−','-')
    spec = SIMPSON.fullmatch(command)
    if not spec:
        return dict(status='needs_clarification',answer_language='pl',answer='Podaj potęgę x, granice i dodatnią tolerancję jako liczbę lub ułamek.')
    result = simpson(command)
    if result['status'] == 'needs_clarification':
        return result
    a,b = map(Fraction,spec.groups()[:2])
    power,tolerance = int(spec[3]),Fraction(spec[5])
    maximum = power*(power-1)*max(abs(a),abs(b))**(power-2) if power>=2 else Fraction(0)
    coefficient = (b-a)**3*maximum/12
    trapezoid = next((n for n in range(1,257) if coefficient/n**2 <= tolerance),None)
    simpson_result = result.get('simpson',{})
    simpson_count = simpson_result.get('subintervals')
    def describe(label,count):
        return f'{label}: {count} podprzedziałów.' if count is not None else f'{label}: brak gwarancji do 256 podprzedziałów.'
    answer = 'Najmniejsze liczby podprzedziałów według granic błędu dla tolerancji '+str(tolerance)+'. '
    answer += describe('Trapezy',trapezoid)+' '+describe('Simpson',simpson_count)
    exact = (b**(power+1)-a**(power+1))/(power+1)
    def first_exact_count(method):
        counts = range(1,257) if method == 'trapezoid' else range(2,257,2)
        for count in counts:
            h = (b-a)/count
            ends = a**power+b**power
            if method == 'trapezoid':
                estimate = h*(ends/2+sum((a+i*h)**power for i in range(1,count)))
            else:
                estimate = h*(ends+sum((4 if i%2 else 2)*(a+i*h)**power for i in range(1,count)))/3
            if abs(estimate-exact) <= tolerance:
                return count
        return None
    actual_trapezoid = first_exact_count('trapezoid')
    actual_simpson = first_exact_count('simpson')
    answer += f'\nPo porównaniu z dokładną całką {exact}. '
    answer += ' '.join(f'{label}: {count} podprzedziałów.' if count is not None else
                       f'{label}: tolerancja nieosiągnięta do 256 podprzedziałów.'
                       for label,count in (('Trapezy',actual_trapezoid),('Simpson',actual_simpson)))

    evaluations = {
        name: count + 1 if count is not None else None
        for name, count in (
            ('trapezoid_guaranteed', trapezoid), ('simpson_guaranteed', simpson_count),
            ('trapezoid_actual', actual_trapezoid), ('simpson_actual', actual_simpson),
        )
    }
    def cost(key):
        value = evaluations[key]
        return str(value) if value is not None else '—'
    answer += ('\nLiczba wartości funkcji na gotowej siatce (trapezy / Simpson): '
               f"z gwarancją {cost('trapezoid_guaranteed')} / {cost('simpson_guaranteed')}, "
               f"po sprawdzeniu błędu {cost('trapezoid_actual')} / {cost('simpson_actual')}.")
    return dict(status='math_quadrature_comparison',answer_language='pl',answer=answer,
                quadrature=dict(tolerance=str(tolerance),exact_integral=str(exact),evaluations=evaluations,
                                actual_trapezoid_subintervals=actual_trapezoid,actual_simpson_subintervals=actual_simpson,
                                trapezoid_subintervals=trapezoid,
                                trapezoid_bound=str(coefficient/trapezoid**2) if trapezoid else None,
                                simpson_subintervals=simpson_count,simpson_bound=simpson_result.get('error_bound')))


def compare_quadrature(text):
    command = text.strip().rstrip('?.!')
    target = re.search(r'\s+przy tolerancji\s+([0-9]{1,8}(?:/[1-9][0-9]{0,7})?)$', command, re.I)
    tolerance = Fraction(target[1]) if target else None
    match = COMPARE_QUADRATURE.fullmatch(command[:target.start()] if target else command)
    if not match:
        return None
    if tolerance is not None and tolerance <= 0:
        return dict(status='needs_clarification',answer_language='pl',answer='Podaj dodatnią tolerancję.')
    result = simpson('Oblicz całkę metodą Simpsona '+match[1])
    if result is None:
        return dict(status='needs_clarification',answer_language='pl',
                    answer='Podaj granice, potęgę x i parzyste n. Przykład: od 0 do 1 z x^4 dx dla n=4.')
    if result['status'] != 'math_simpson':
        return result
    spec = SIMPSON.fullmatch(('Oblicz całkę metodą Simpsona '+match[1]).replace('−','-'))
    a, b = map(Fraction, spec.groups()[:2])
    power, n = int(spec[3]), int(spec[4])
    h = (b-a)/n
    approximation = h*((a**power+b**power)/2+sum((a+i*h)**power for i in range(1,n)))
    maximum = power*(power-1)*max(abs(a),abs(b))**(power-2) if power>=2 else Fraction(0)
    bound = (b-a)*h**2*maximum/12
    simpson_info = result['simpson']
    simpson_bound = Fraction(simpson_info['error_bound'])
    better = 'simpson' if simpson_bound<bound else 'trapezoid' if bound<simpson_bound else 'equal'
    conclusion = {'simpson':'Mniejszą gwarantowaną granicę błędu ma metoda Simpsona.',
                  'trapezoid':'Mniejszą gwarantowaną granicę błędu ma metoda trapezów.',
                  'equal':'Obie metody mają tę samą granicę błędu.'}[better]
    answer = (f'Dla n = {n} i kroku h = {h} metoda trapezów daje {approximation}, z błędem ≤ {bound}.\n'
              f"Metoda Simpsona daje {simpson_info['approximation']}, z błędem ≤ {simpson_bound}. {conclusion}")
    exact = (b**(power+1)-a**(power+1))/(power+1)
    trapezoid_error = abs(approximation-exact)
    simpson_error = abs(Fraction(simpson_info['approximation'])-exact)
    answer += (f'\nDokładna całka wynosi {exact}. Rzeczywisty błąd trapezów to {trapezoid_error}, '
               f'a Simpsona {simpson_error}.')
    refinement = None
    if 2*n <= 256:
        step = h/2
        # The refined grid reuses all coarse nodes and adds n midpoints.
        midpoints = sum((a+(2*i+1)*step)**power for i in range(n))
        fine_trapezoid = (approximation + h*midpoints)/2
        fine_simpson = (4*fine_trapezoid-approximation)/3
        fine_trapezoid_error = abs(fine_trapezoid-exact)
        fine_simpson_error = abs(fine_simpson-exact)
        from math import log2
        orders = {}
        for name, coarse, fine in (
            ('trapezoid', trapezoid_error, fine_trapezoid_error),
            ('simpson', simpson_error, fine_simpson_error),
        ):
            orders[name] = (log2(coarse.numerator)-log2(coarse.denominator)
                            -log2(fine.numerator)+log2(fine.denominator)) if coarse and fine else None
        def format_order(value):
            return f'{value:.3g}' if value is not None else 'nieokreślony przy błędzie zerowym'
        answer += (f'\nObserwowany rząd na tej parze siatek: trapezy {format_order(orders["trapezoid"])}, '
                   f'Simpson {format_order(orders["simpson"])}.')
        richardson = {}
        for name, coarse, fine, order in (
            ('trapezoid', approximation, fine_trapezoid, 2),
            ('simpson', Fraction(simpson_info['approximation']), fine_simpson, 4),
        ):
            extrapolated = fine + (fine-coarse)/(2**order-1)
            richardson[name] = dict(approximation=str(extrapolated), error=str(abs(extrapolated-exact)))
        answer += (f"\nEkstrapolacja Richardsona z tych samych wartości daje "
                   f"{richardson['trapezoid']['approximation']} dla trapezów "
                   f"oraz {richardson['simpson']['approximation']} dla Simpsona. "
                   f"Błędy bezwzględne wynoszą odpowiednio {richardson['trapezoid']['error']} "
                   f"i {richardson['simpson']['error']}.")
        refinement = dict(subintervals=2*n, additional_evaluations=n, observed_order=orders, richardson=richardson,
                          trapezoid_error=str(fine_trapezoid_error),
                          simpson_error=str(fine_simpson_error))
        answer += (f'\nPo podwojeniu do {2*n} podprzedziałów błędy wynoszą '
                   f'{fine_trapezoid_error} dla trapezów i {fine_simpson_error} dla Simpsona. '
                   f'Przy ponownym użyciu poprzednich wartości potrzeba {n} nowych obliczeń.')
        if 4*n <= 256:
            quarter_step = step/2
            midpoints = sum((a+(2*i+1)*quarter_step)**power for i in range(2*n))
            finest_trapezoid = (fine_trapezoid + step*midpoints)/2
            finest_simpson = (4*finest_trapezoid-fine_trapezoid)/3
            next_orders = {}
            for name, middle, finest in (
                ('trapezoid', fine_trapezoid_error, abs(finest_trapezoid-exact)),
                ('simpson', fine_simpson_error, abs(finest_simpson-exact)),
            ):
                next_orders[name] = (log2(middle.numerator)-log2(middle.denominator)
                                     -log2(finest.numerator)+log2(finest.denominator)) if middle and finest else None
            refinement['third_grid'] = dict(subintervals=4*n, additional_evaluations=2*n,
                                             observed_order=next_orders)
            answer += (f"\nNa siatce z {4*n} podprzedziałami kolejny obserwowany rząd wynosi "
                       f"{format_order(next_orders['trapezoid'])} dla trapezów i "
                       f"{format_order(next_orders['simpson'])} dla Simpsona. "
                       f"Przejście z {2*n} do {4*n} wymaga {2*n} nowych wartości funkcji.")
            coarse_delta = fine_simpson - Fraction(simpson_info['approximation'])
            fine_delta = finest_simpson - fine_simpson
            # Accept a signed reduction within 25% of the asymptotic factor 16.
            consistent = bool(fine_delta and 12 <= coarse_delta/fine_delta <= 20)
            estimate = abs(fine_delta)/15 if consistent else None
            refinement['third_grid']['simpson_error_estimate'] = dict(
                estimate=str(estimate) if estimate is not None else None,
                actual_error=str(abs(finest_simpson-exact)),
                consistent=consistent,
            )
            if consistent:
                answer += (f"\nRóżnice między wynikami Simpsona dają szacunek błędu {estimate} na najgęstszej siatce. "
                           f"Dla tej całki rzeczywisty błąd wynosi {abs(finest_simpson-exact)}. "
                           "Szacunek opiera się na zaobserwowanym zachowaniu metody i nie daje gwarancji.")
            else:
                answer += ("\nRóżnice między siatkami są zerowe lub ich stosunek odbiega od 16. "
                           "Na tej podstawie nie podaję szacunku błędu.")
    tolerance_check = None
    if tolerance is not None:
        estimate_info = (refinement or {}).get('third_grid', {}).get('simpson_error_estimate', {})
        estimate_value = estimate_info.get('estimate')
        estimated = Fraction(estimate_value) <= tolerance if estimate_value is not None else None
        actual_value = estimate_info.get('actual_error')
        actual = Fraction(actual_value) <= tolerance if actual_value is not None else None
        tolerance_check = dict(tolerance=str(tolerance), estimated_met=estimated, actual_met=actual)
        answer += f'\nTolerancja {tolerance} na trzeciej siatce. '
        if estimated is None:
            answer += 'Szacunek z różnic siatek jest niedostępny. '
        else:
            answer += 'Według szacunku tolerancja jest osiągnięta. ' if estimated else 'Według szacunku tolerancja jest przekroczona. '
        if actual is not None:
            answer += 'Dokładna całka potwierdza osiągnięcie tolerancji.' if actual else 'Porównanie z dokładną całką wykazuje przekroczenie tolerancji.'
    return dict(status='math_quadrature_comparison',answer_language='pl',answer=answer,
                quadrature=dict(tolerance_check=tolerance_check,exact_integral=str(exact),refinement=refinement,trapezoid_error=str(trapezoid_error),
                                simpson_error=str(simpson_error),trapezoid=dict(approximation=str(approximation),error_bound=str(bound)),
                                simpson=simpson_info,smaller_bound=better))


SMOOTH_SIMPSON = re.compile(
    r'^(?:oblicz|oszacuj)\s+całkę metodą Simpsona od\s+(-?\d{1,2}|-?pi|−?π)\s+'
    r'do\s+(-?\d{1,2}|-?pi|−?π)\s+z\s+(exp\(x\)|(?:exp\(-(?:[1-9]\*)?x\)\s*\*\s*)?(?:sin|cos)\((?:[1-9][0-9]?\*)?x\))\s*dx\s+(?:dla\s+n\s*=\s*(\d{1,3})(?:\s+przy tolerancji\s+([0-9]{1,8}(?:/[1-9][0-9]{0,7})?))?|z\s+błędem\s*(?:≤|<=)\s*([0-9]{1,8}(?:/[1-9][0-9]{0,7})?))$',
    re.I,
)


def smooth_simpson(text):
    import math

    match = SMOOTH_SIMPSON.fullmatch(text.strip().replace('−','-').rstrip('?.!'))
    if not match:
        return None
    def endpoint(raw):
        raw = raw.lower().replace('π','pi')
        return -math.pi if raw == '-pi' else math.pi if raw == 'pi' else int(raw)

    a, b = map(endpoint, match.groups()[:2])
    formula = match[3].lower()
    envelope = re.match(r'exp\(-(?:(\d)\*)?x\)\s*\*\s*', formula)
    damping = int(envelope[1] or 1) if envelope else 0
    if envelope:
        formula = formula[envelope.end():]
    name, argument = formula[:-1].split('(')
    frequency = int(argument.split('*')[0]) if '*' in argument else 1
    automatic = match[4] is None
    n = int(match[4]) if not automatic else 2
    if not -10 <= a < b <= 10 or not 2 <= n <= 64 or n % 2:
        return dict(status='needs_clarification', answer_language='pl',
                    answer='Podaj rosnące granice między −10 a 10 i parzyste n od 2 do 64.')
    tolerance = Fraction(match[5] or match[6]) if match[5] or match[6] else None
    if tolerance is not None and tolerance <= 0:
        return dict(status='needs_clarification', answer_language='pl', answer='Podaj dodatnią tolerancję.')
    function = {'exp': math.exp, 'sin': lambda x: math.sin(frequency*x), 'cos': lambda x: math.cos(frequency*x)}[name]
    if damping:
        oscillation = function
        function = lambda x: math.exp(-damping*x)*oscillation(x)
    # Bounds use rational arithmetic. e < 3, and exp(b) <= 1 for b <= 0.
    maximum_fourth = 3**max(0, b) if name == 'exp' and type(b) is int else 1
    if name == 'exp' and type(b) is not int:
        maximum_fourth = 3**max(0, math.ceil(b))
    if name != 'exp':
        maximum_fourth = frequency**4
    if damping:
        maximum_fourth = (damping**2+frequency**2)**2 * 3**max(0, math.ceil(-damping*a))
    def rational_endpoint(value, upper):
        if type(value) is int:
            return Fraction(value)
        lo, hi = Fraction(314159,100000), Fraction(314160,100000)
        return (hi if upper else lo) if value > 0 else -(lo if upper else hi)
    length_bound = rational_endpoint(b, True)-rational_endpoint(a, False)
    coefficient = length_bound**5*maximum_fourth/180

    previous_bound = None
    if automatic:
        n = next((count for count in range(2,65,2) if coefficient/(4*count)**4 <= tolerance),None)
        if n is None:
            return dict(status='math_smooth_simpson_unresolved',answer_language='pl',
                        answer='Nawet 256 podprzedziałów nie daje gwarancji zadanej dokładności według tego oszacowania.')
        if n > 2:
            previous_bound = str(coefficient/(4*(n-2))**4)
    size = 4*n
    quadrature_bound = coefficient/size**4
    step = (b-a)/size
    values = [function(a+i*step) for i in range(size+1)]
    def approximate(stride):
        samples = values[::stride]
        return step*stride/3*math.fsum(
            value*(1 if i in (0,len(samples)-1) else 4 if i%2 else 2)
            for i,value in enumerate(samples))

    coarse, middle, fine = (approximate(stride) for stride in (4,2,1))
    first, second = middle-coarse, fine-middle
    floor = 32*math.ulp(max(abs(coarse),abs(middle),abs(fine)))
    ratio = first/second if abs(second)>floor else None
    estimate = abs(second)/15 if ratio is not None and 12 <= ratio <= 20 else None
    exact = math.exp(a)*math.expm1(b-a) if name=='exp' else (math.cos(frequency*a)-math.cos(frequency*b))/frequency
    if name == 'cos':
        exact = (math.sin(frequency*b)-math.sin(frequency*a))/frequency
    if damping:
        import cmath
        exponent = complex(-damping, frequency)
        integral = (cmath.exp(exponent*b)-cmath.exp(exponent*a))/exponent
        exact = integral.imag if name == 'sin' else integral.real
    if name != 'exp':
        # A coarse grid can repeatedly sample the same phase.
        if (b-a)*frequency/(2*n) > math.pi/2:
            estimate = None
    error = abs(fine-exact)
    answer = f'Simpson na siatkach {n}, {2*n} i {size}. Wynik na najgęstszej siatce {fine:.12g}. '
    if automatic:
        answer += f'Dobrałem najmniejszą obsługiwaną siatkę z gwarancją. Ma {size} podprzedziałów. '
    if estimate is None:
        answer += 'Różnice między siatkami nie pozwalają wiarygodnie oszacować błędu. '
    else:
        answer += f'Szacowany błąd {estimate:.6g}. '
    answer += (f'Granica błędu metody Simpsona {float(quadrature_bound):.6g} (wartość zaokrąglona). '
               'Granica dotyczy reguły całkowania w arytmetyce dokładnej. ')
    answer += f'Wartość odniesienia z funkcji pierwotnej {exact:.12g}, różnica {error:.6g}.'
    tolerance_check = None
    if tolerance is not None:
        guaranteed = quadrature_bound <= tolerance
        estimated = Fraction(estimate) <= tolerance if estimate is not None else None
        tolerance_check = dict(tolerance=str(tolerance), guaranteed_met=guaranteed, estimated_met=estimated)
        answer += f' Tolerancja {tolerance}. '
        answer += ('Granica błędu reguły gwarantuje tę dokładność.' if guaranteed else
                   'Granica błędu reguły jest za duża, żeby zagwarantować tę dokładność.')
        if estimated is not None:
            answer += (' Szacunek z siatek mieści się w tolerancji.' if estimated else
                       ' Szacunek z siatek przekracza tolerancję.')
    return dict(status='math_smooth_simpson',answer_language='pl',answer=answer,
                simpson=dict(grids=[n,2*n,size],approximation=fine,reference=exact,
                             estimated_error=estimate,reference_error=error,quadrature_error_bound=str(quadrature_bound),
                             ratio=ratio,evaluations=size+1,tolerance_check=tolerance_check,
                             automatic_grid=automatic,previous_grid_bound=previous_bound))


ADAPTIVE_SIMPSON = re.compile(
    r'^oblicz całkę adaptacyjną metodą Simpsona od\s+(-?[0-9]{1,2})\s+do\s+(-?[0-9]{1,2})\s+'
    r'z\s+exp\(-([1-9])\*x\)\s*\*\s*(sin|cos)\(([1-9][0-9]?)\*x\)\s*dx\s+'
    r'z błędem\s*(?:≤|<=)\s*([0-9]{1,8}(?:/[1-9][0-9]{0,7})?)$', re.I,
)


def adaptive_simpson(text):
    import heapq
    import math

    match = ADAPTIVE_SIMPSON.fullmatch(text.strip().replace('−','-').rstrip('?.!'))
    if not match:
        return None
    a, b, damping = map(int, match.groups()[:3])
    frequency, tolerance = int(match[5]), Fraction(match[6])
    if not -10 <= a < b <= 10 or tolerance <= 0:
        return dict(status='needs_clarification',answer_language='pl',
                    answer='Podaj rosnące granice od −10 do 10 i dodatnią tolerancję.')
    oscillation = math.sin if match[4].lower() == 'sin' else math.cos
    @lru_cache(maxsize=None)
    def value(x):
        return math.exp(-damping*float(x))*oscillation(frequency*float(x))

    def panel(left,right):
        width = right-left
        z = damping*left
        envelope = 3**math.ceil(-z) if z < 0 else 1/(1+z+z*z/2+z**3/6)
        bound = width**5*(damping**2+frequency**2)**2*envelope/2880
        middle = (left+right)/2
        area = float(width)/6*(value(left)+4*value(middle)+value(right))
        return -bound,left,right,area

    heap = [panel(Fraction(a),Fraction(b))]
    total = -heap[0][0]
    while total > tolerance and len(heap) < 128:
        negative,left,right,_ = heapq.heappop(heap)
        middle = (left+right)/2
        first,second = panel(left,middle),panel(middle,right)
        total += negative-first[0]-second[0]
        heapq.heappush(heap,first)
        heapq.heappush(heap,second)
    result = math.fsum(item[3] for item in heap)
    met = total <= tolerance
    outcome = 'Granica błędu reguły spełnia tolerancję w arytmetyce dokładnej.' if met else 'Do 128 paneli nie uzyskano gwarancji tolerancji.'
    return dict(status='math_adaptive_simpson',answer_language='pl',
                answer=f'Przybliżenie {result:.12g}. Panele Simpsona {len(heap)}, obliczenia funkcji {value.cache_info().misses}. Granica błędu około {float(total):.6g}. {outcome}',
                adaptive_simpson=dict(approximation=result,quadrature_error_bound=str(total),guaranteed_met=met,
                                      panels=len(heap),evaluations=value.cache_info().misses,
                                      intervals=[[str(item[1]),str(item[2])] for item in sorted(heap,key=lambda item:item[1])]))


IMPROPER_POWER = re.compile(
    r'^(?:oblicz|zbadaj)\s+całkę niewłaściwą od\s+0\s+do\s+'
    r'([0-9]{1,4}(?:/[1-9][0-9]{0,3})?)\s+z\s+x\^'
    r'(?:\((-?[0-9]{1,4}(?:/[1-9][0-9]{0,3})?)\)|(-?[0-9]{1,4}))\s*dx$', re.I,
)


def improper_power(text):
    match = IMPROPER_POWER.fullmatch(text.strip().replace('−','-').rstrip('?.!'))
    if not match:
        return None
    upper, power = Fraction(match[1]), Fraction(match[2] or match[3])
    if upper <= 0:
        return dict(status='needs_clarification', answer_language='pl', answer='Podaj dodatnią górną granicę.')
    shifted = power + 1
    converges = shifted > 0
    value = None
    if converges:
        if upper == 1:
            value = str(1/shifted)
        elif shifted.denominator == 1 and shifted <= 32:
            value = str(upper**shifted.numerator/shifted)
        else:
            value = f'({upper})^({shifted}) / ({shifted})'
        reason = f'Ponieważ p + 1 = {shifted} > 0, wyraz ε^({shifted}) dąży do zera.'
        answer = f'{reason} Całka jest zbieżna i wynosi {value}.'
    elif shifted == 0:
        answer = f'Całka jest rozbieżna do +∞. Różnica ln({upper}) − ln(ε) rośnie bez ograniczenia, gdy ε maleje do zera.'
    else:
        answer = f'Całka jest rozbieżna do +∞. Ponieważ p + 1 = {shifted} < 0, składnik −ε^({shifted}) / ({shifted}) rośnie bez ograniczenia.'
    return dict(status='math_improper_power', answer_language='pl', answer=answer,
                improper_integral=dict(converges=converges, value=value, power=str(power), upper=str(upper)))


TRIANGLE_COORDINATES = re.compile(
    r'^przeanalizuj trójkąt\s+' + r'\s*,?\s+'.join(
        label+r'\s*\(\s*(-?[0-9]{1,5})\s*,\s*(-?[0-9]{1,5})\s*\)' for label in 'ABC'),
    re.I,
)


def triangle_coordinates(text):
    match = TRIANGLE_COORDINATES.fullmatch(text.strip().replace('−','-').rstrip('?.!'))
    if not match:
        return None
    ax, ay, bx, by, cx, cy = map(int, match.groups())
    ux, uy, vx, vy = bx-ax, by-ay, cx-ax, cy-ay
    squares = [ux**2+uy**2, (cx-bx)**2+(cy-by)**2, vx**2+vy**2]
    determinant = ux*vy-uy*vx
    area = Fraction(abs(determinant),2)
    lines = [f'1. Kwadraty długości boków: AB² = {squares[0]}, BC² = {squares[1]}, CA² = {squares[2]}.',
             f'2. Pole to połowa modułu wyznacznika: |{ux}·({vy}) − ({uy})·({vx})|/2 = {area}.']
    kind = 'zdegenerowany'
    if not determinant:
        lines.append('3. Punkty leżą na jednej prostej lub się pokrywają. Pole wynosi zero i trójkąt nie powstaje.')
    else:
        a,b,c = sorted(squares)
        kind = 'prostokątny' if a+b==c else 'ostrokątny' if a+b>c else 'rozwartokątny'
        sides = {1:'równoboczny',2:'równoramienny',3:'różnoboczny'}[len(set(squares))]
        lines.append(f'3. Porównuję sumę {a} + {b} = {a+b} z {c}. Trójkąt jest {kind} i {sides}.')
    perimeter = centroid = None
    if determinant:
        from math import isqrt

        lengths = [str(isqrt(square)) if isqrt(square)**2 == square else f'√{square}' for square in squares]
        perimeter = str(sum(map(int, lengths))) if all(value.isdecimal() for value in lengths) else ' + '.join(lengths)
        centroid = [str(Fraction(ax+bx+cx,3)), str(Fraction(ay+by+cy,3))]
        lines.extend([
            f'4. Obwód to suma długości boków: {" + ".join(lengths)} = {perimeter}.' if all(value.isdecimal() for value in lengths)
            else f'4. Obwód to suma długości boków: {perimeter}.',
            f'5. Środek ciężkości to średnia współrzędnych wierzchołków: '
            f'(({ax} + {bx} + {cx})/3, ({ay} + {by} + {cy})/3) = ({", ".join(centroid)}).',
        ])
    side_lines, heights = {}, {}
    if determinant:
        from math import gcd

        for name, (x1,y1,x2,y2), square in zip(
            ('AB','BC','CA'), ((ax,ay,bx,by),(bx,by,cx,cy),(cx,cy,ax,ay)), squares
        ):
            a, b = y2-y1, x1-x2
            divisor = gcd(a,b)
            a, b = a//divisor, b//divisor
            if a < 0 or a == 0 and b < 0:
                a, b = -a, -b
            c = -a*x1-b*y1
            side_lines[name] = [a,b,c]
            height = str(Fraction(abs(determinant),int(lengths[len(heights)]))) if lengths[len(heights)].isdecimal() else f'{abs(determinant)}/√{square}'
            heights[name] = height
        equations = ', '.join(f'{name}: {a}·x {b:+d}·y {c:+d} = 0' for name,(a,b,c) in side_lines.items())
        measures = ', '.join(f'h do {name} = {height}' for name,height in heights.items())
        lines.extend([f'6. Proste wyznaczam z par wierzchołków. {equations}.',
                      f'7. Z pola A = bok·wysokość/2 wynika {measures}.'])
    altitude_lines, orthocenter = {}, None
    if determinant:
        for side, (px, py) in zip(('AB', 'BC', 'CA'), ((cx, cy), (ax, ay), (bx, by))):
            a, b, _ = side_lines[side]
            # Rotate the normal of the side to obtain the altitude normal.
            a, b = -b, a
            if a < 0 or (a == 0 and b < 0):
                a, b = -a, -b
            altitude_lines[side] = [a, b, -a*px-b*py]
        a, b, c = altitude_lines['AB']
        u, v, w = altitude_lines['BC']
        divisor = a*v-b*u
        orthocenter = [str(Fraction(b*w-c*v, divisor)), str(Fraction(c*u-a*w, divisor))]
        equations = ', '.join(f'do {side}: {a}·x {b:+d}·y {c:+d} = 0'
                              for side, (a,b,c) in altitude_lines.items())
        lines.append(f'8. Każda wysokość przechodzi przez przeciwległy wierzchołek i jest prostopadła do boku. {equations}.')
        lines.append(f'9. Z układu równań wysokości do AB i BC otrzymuję ortocentrum H = ({", ".join(orthocenter)}).')
    circumcircle = None
    if determinant:
        # Equal squared distances to A and B, then to A and C.
        ab = bx*bx+by*by-ax*ax-ay*ay
        ac = cx*cx+cy*cy-ax*ax-ay*ay
        ox = Fraction(ab*vy-uy*ac,2*determinant)
        oy = Fraction(ux*ac-ab*vx,2*determinant)
        radius_squared = (ox-ax)**2+(oy-ay)**2
        circumcircle = dict(center=[str(ox),str(oy)], radius_squared=str(radius_squared))
        lines.append(f'10. Symetralne wyznaczam z równej odległości od końców boku. '
                     f'Rozwiązuję układ: {2*ux}·x + ({2*uy})·y = {ab} oraz '
                     f'{2*vx}·x + ({2*vy})·y = {ac}.')
        lines.append(f'11. Ich przecięcie daje środek O = ({ox}, {oy}). '
                     f'Promień to odległość od A, czyli √({radius_squared}).')
    incircle = None
    if determinant:
        # The barycentric weights are the lengths of the opposite sides.
        weights = [lengths[1], lengths[2], lengths[0]]
        def weighted_coordinate(coordinates):
            if all(weight.isdecimal() for weight in weights):
                return str(Fraction(sum(int(w)*v for w,v in zip(weights, coordinates)),int(perimeter)))
            numerator = ' + '.join(f'({v})·{w}' for v,w in zip(coordinates,weights))
            return f'({numerator}) / ({perimeter})'
        center = [weighted_coordinate((ax,bx,cx)),weighted_coordinate((ay,by,cy))]
        radius = str(Fraction(abs(determinant),int(perimeter))) if perimeter.isdecimal() else f'{abs(determinant)} / ({perimeter})'
        incircle = dict(center=center,radius=radius)
        lines.append(f'12. Środek okręgu wpisanego to przecięcie dwusiecznych. '
                     f'Współrzędne wierzchołków ważę długościami przeciwległych boków: I = ({", ".join(center)}).')
        lines.append(f'13. Pole to promień razy połowa obwodu. Promień okręgu wpisanego wynosi {radius}.')
    euler_line = None
    if determinant:
        from math import gcd, lcm

        gx, gy = map(Fraction, centroid)
        hx, hy = map(Fraction, orthocenter)
        dx, dy = gx-ox, gy-oy
        if not (dx or dy):
            lines.append('14. Punkty O, G i H pokrywają się i nie wyznaczają jednej prostej Eulera.')
        else:
            coefficients = (dy, -dx, dx*oy-dy*ox)
            denominator = lcm(*(c.denominator for c in coefficients))
            integers = [int(c*denominator) for c in coefficients]
            divisor = gcd(*integers)
            sign = 1 if next(c for c in integers if c) > 0 else -1
            a,b,c = (sign*v//divisor for v in integers)
            verified = (hx-gx,hy-gy) == (2*dx,2*dy)
            euler_line = dict(coefficients=[a,b,c], ratio='1:2' if verified else None)
            equation = ' '.join(term for term in (
                f'{a}x' if a else '', f'{b:+d}y' if a and b else f'{b}y' if b else '',
                f'{c:+d}' if c else '') if term)
            lines.append(f'14. Punkty O = ({ox}, {oy}) i G = ({gx}, {gy}) wyznaczają prostą Eulera {equation} = 0.')
            if verified:
                lines.append(f'15. H = ({hx}, {hy}). Wektor GH jest dwa razy dłuższy od OG i ma ten sam zwrot, więc OG:GH = 1:2.')
    nine_point_circle = None
    if determinant:
        nx, ny = (ox+hx)/2, (oy+hy)/2
        radius2 = radius_squared/4
        vertices = ((ax, ay), (bx, by), (cx, cy))
        points = {}
        for i, side in enumerate(('AB', 'BC', 'CA')):
            x1,y1 = vertices[i]
            x2,y2 = vertices[(i+1)%3]
            px,py = vertices[(i+2)%3]
            dx,dy = x2-x1,y2-y1
            projection = Fraction((px-x1)*dx+(py-y1)*dy, squares[i])
            points[f'M_{side}'] = (Fraction(x1+x2,2),Fraction(y1+y2,2))
            points[f'D_{side}'] = (x1+projection*dx,y1+projection*dy)
        for label,(x,y) in zip('ABC',vertices):
            points[f'M_{label}H'] = ((x+hx)/2,(y+hy)/2)
        verified = all((x-nx)**2+(y-ny)**2 == radius2 for x,y in points.values())
        nine_point_circle = dict(center=[str(nx),str(ny)],radius_squared=str(radius2),
                                 points={key:list(map(str,point)) for key,point in points.items()},
                                 verified=verified)
        lines.append(f'Okrąg dziewięciu punktów. Środek odcinka OH to N = ({nx}, {ny}), a połowa promienia okręgu opisanego daje √({radius2}).')
        lines.append('Sprawdzam odległości od N dla środków boków, spodków wysokości i środków odcinków AH, BH i CH. '
                     + ('Wszystkie dziewięć punktów spełnia równanie okręgu.' if verified else 'Nie potwierdzono wszystkich odległości.'))
    euler_distance = None
    if determinant:
        # Multiply OI² = R² − 2Rr by P² to keep all arithmetic exact.
        # R = AB·BC·CA / (2|det|), r = |det|/P.
        import sympy as sp

        sides = [sp.sqrt(square) for square in squares]
        ab, bc, ca = sides
        p = ab+bc+ca
        dx = bc*(ax-ox)+ca*(bx-ox)+ab*(cx-ox)
        dy = bc*(ay-oy)+ca*(by-oy)+ab*(cy-oy)
        left = sp.expand(dx**2+dy**2)
        right = sp.expand(radius_squared*p**2-ab*bc*ca*p)
        verified = sp.expand(left-right) == 0
        distance_squared = sp.simplify(left/p**2)
        expected = sp.simplify(right/p**2)
        euler_distance = dict(distance_squared=str(distance_squared), expected=str(expected), verified=verified)
        lines.append(f'Twierdzenie Eulera. Z położenia O i I otrzymuję OI² = {distance_squared}. '
                     f'Z promieni R i r otrzymuję R(R − 2r) = {expected}. '
                     + ('Równość potwierdzona dokładnie.' if verified else 'Nie potwierdzono równości.'))
    feuerbach = None
    if determinant:
        # Work with squared distances multiplied by the squared perimeter.
        dx = bc*(ax-nx)+ca*(bx-nx)+ab*(cx-nx)
        dy = bc*(ay-ny)+ca*(by-ny)+ab*(cy-ny)
        left = sp.expand(dx**2+dy**2)
        right = sp.expand(radius2*p**2-ab*bc*ca*p/2+determinant**2)
        verified = sp.expand(left-right) == 0
        distance_squared = sp.simplify(left/p**2)
        expected = sp.simplify(right/p**2)
        relation = ('coincident' if left == 0 else 'internally_tangent') if verified else 'unresolved'
        feuerbach = dict(distance_squared=str(distance_squared), expected=str(expected),
                         verified=verified, relation=relation)
        if relation == 'internally_tangent':
            outer_radius = sp.sqrt(radius2)
            inner_radius = abs(determinant)/p
            separation = outer_radius-inner_radius
            if separation.is_positive is True:
                point = (sp.simplify(nx+outer_radius*dx/(p*separation)),
                         sp.simplify(ny+outer_radius*dy/(p*separation)))
                feuerbach['tangency_point'] = list(map(str,point))
                lines.append(f'Punkt styczności leży na półprostej od N przez I, w odległości R/2 od N: ({point[0]}, {point[1]}).')
        conclusion = {
            'coincident':'Okręgi się pokrywają.',
            'internally_tangent':'Okręgi są styczne wewnętrznie.',
            'unresolved':'Nie potwierdzono styczności.',
        }[relation]
        lines.append(f'Twierdzenie Feuerbacha. NI² = {distance_squared}, '
                     f'a kwadrat różnicy promieni (R/2 − r)² = {expected}. {conclusion}')
    excircles = {}
    if determinant:
        vertices = ((ax,ay),(bx,by),(cx,cy))
        outer_radius = sp.sqrt(radius2)
        for index,label in enumerate('ABC'):
            weights = [bc,ca,ab]
            weights[index] = -weights[index]
            denominator = sum(weights)
            cx_num,cy_num = (sum(w*point[axis] for w,point in zip(weights,vertices)) for axis in (0,1))
            dx_num,dy_num = cx_num-nx*denominator,cy_num-ny*denominator
            radius = abs(determinant)/denominator
            center = [sp.factor(cx_num/denominator),sp.factor(cy_num/denominator)]
            left = sp.expand(dx_num**2+dy_num**2)
            right = sp.expand((outer_radius*denominator+abs(determinant))**2)
            verified = sp.expand(left-right) == 0
            excircles[label] = dict(center=list(map(str,center)),radius=str(radius),externally_tangent=verified)
            conclusion = 'styczność zewnętrzna potwierdzona' if verified else 'styczność nierozstrzygnięta'
            lines.append(f'Okrąg dopisany naprzeciw {label}: środek ({center[0]}, {center[1]}), promień {radius}. '
                         f'Porównuję kwadrat odległości środków z kwadratem sumy promieni: {conclusion}.')
    return dict(status='math_triangle_coordinates',answer_language='pl',answer='\n'.join(lines),
                triangle=dict(vertices=[[ax,ay],[bx,by],[cx,cy]],squared_sides=squares,area=str(area),kind=kind,perimeter=perimeter,centroid=centroid,
                              side_lines=side_lines,heights=heights,
                              altitude_lines=altitude_lines,orthocenter=orthocenter,circumcircle=circumcircle,incircle=incircle,euler_line=euler_line,nine_point_circle=nine_point_circle,euler_distance=euler_distance,feuerbach=feuerbach,excircles=excircles))


def compare_triangles(text):
    from itertools import permutations
    from math import isqrt

    match = re.fullmatch(r'porównaj trójkąty\s+(.+?)\s*;\s*(.+)', text.strip().rstrip('?.!'), re.I)
    if not match:
        return None
    first, second = (triangle_coordinates('Przeanalizuj trójkąt '+part) for part in match.groups())
    if not first or not second:
        return dict(status='needs_clarification',answer_language='pl',
                    answer='Podaj trzy punkty A, B, C dla każdego trójkąta i oddziel trójkąty średnikiem.')
    one,two = first['triangle'],second['triangle']
    if 'zdegenerowany' in (one['kind'],two['kind']):
        return dict(status='needs_clarification',answer_language='pl',
                    answer='Co najmniej jeden zestaw punktów nie tworzy trójkąta.')
    vertices = two['vertices']
    for order in permutations(range(3)):
        points = [vertices[i] for i in order]
        squares = [sum((a-b)**2 for a,b in zip(points[i], points[(i+1)%3])) for i in range(3)]
        ratios = [Fraction(new,old) for new,old in zip(squares,one['squared_sides'])]
        if len(set(ratios)) == 1:
            ratio = ratios[0]
            a,b = isqrt(ratio.numerator),isqrt(ratio.denominator)
            scale = str(Fraction(a,b)) if a*a==ratio.numerator and b*b==ratio.denominator else f'√({ratio})'
            mapping = ', '.join(f'{label} → {"ABC"[index]}' for label,index in zip('ABC',order))
            def orientation(vertices):
                (ax, ay), (bx, by), (cx, cy) = vertices
                return (bx-ax)*(cy-ay)-(by-ay)*(cx-ax)

            congruent = ratio == 1
            same_orientation = orientation(one['vertices'])*orientation(points) > 0
            relation = 'Trójkąty są przystające.' if congruent else 'Skala różni się od 1, więc trójkąty nie są przystające.'
            direction = ('To przyporządkowanie zachowuje orientację.' if same_orientation
                         else 'To przyporządkowanie odwraca orientację.')
            (ax,ay),(bx,by),_ = one['vertices']
            (px,py),(qx,qy),_ = points
            u,v = bx-ax,by-ay
            w,z = qx-px,qy-py
            sign = 1 if same_orientation else -1
            denominator = u*u+v*v
            m = Fraction(u*w+sign*v*z,denominator)
            n = Fraction(u*z-sign*v*w,denominator)
            tx,ty = px-m*ax+sign*n*ay,py-n*ax-sign*m*ay
            transform = dict(matrix=[[str(m),str(-sign*n)],[str(n),str(sign*m)]],
                             translation=[str(tx),str(ty)])
            formula = (f' Przekształcenie: x′ = ({m})x + ({-sign*n})y + ({tx}), '
                       f'y′ = ({n})x + ({sign*m})y + ({ty}).')
            # The linear part is a scaled orthogonal matrix, so M inverse is M transpose divided by k².
            inverse_matrix = [[m/ratio,n/ratio],[-sign*n/ratio,sign*m/ratio]]
            inverse_offset = [-sum(c*v for c,v in zip(row,(tx,ty))) for row in inverse_matrix]
            inverse_transform = dict(matrix=[list(map(str,row)) for row in inverse_matrix],
                                     translation=list(map(str,inverse_offset)))
            (a,b),(c,d) = inverse_matrix
            ex,ey = inverse_offset
            formula += (f' Przekształcenie odwrotne: x = ({a})x′ + ({b})y′ + ({ex}), '
                        f'y = ({c})x′ + ({d})y′ + ({ey}).')
            a,b,c,d = 1-m,sign*n,-n,1-sign*m
            det = a*d-b*c
            if det:
                fixed = [(tx*d-b*ty)/det,(a*ty-tx*c)/det]
                fixed_points = dict(kind='point',coordinates=list(map(str,fixed)))
                formula += f' Punkt stały: ({fixed[0]}, {fixed[1]}).'
            elif not any((a,b,c,d)):
                fixed_points = dict(kind='none' if tx or ty else 'plane')
                formula += ' Brak punktów stałych.' if tx or ty else ' Każdy punkt płaszczyzny jest stały.'
            elif a*ty != c*tx or b*ty != d*tx:
                fixed_points = dict(kind='none')
                formula += ' Brak punktów stałych.'
            else:
                u,v,w = (a,b,tx) if a or b else (c,d,ty)
                fixed_points = dict(kind='line',equation=list(map(str,(u,v,w))))
                formula += f' Punkty stałe tworzą prostą ({u})x + ({v})y = {w}.'
            if congruent:
                if same_orientation:
                    kind = ('tożsamość' if fixed_points['kind']=='plane' else
                            'przesunięcie' if fixed_points['kind']=='none' else 'obrót')
                else:
                    kind = 'odbicie osiowe' if fixed_points['kind']=='line' else 'odbicie z poślizgiem'
            elif not same_orientation:
                kind = 'podobieństwo odwracające orientację'
            else:
                kind = 'jednokładność' if not n else 'obrót ze zmianą skali'
            formula += f' Rodzaj przekształcenia: {kind}.'
            parameters = {}
            if kind in ('obrót', 'obrót ze zmianą skali'):
                from math import atan2, degrees
                angle = degrees(atan2(n,m))
                parameters['rotation_degrees'] = angle
                formula += f' Kąt obrotu około {angle:.8g}° (dodatni przeciwnie do ruchu wskazówek zegara).'
            elif kind == 'jednokładność':
                parameters['signed_scale'] = str(m)
                formula += f' Współczynnik jednokładności ze znakiem: {m}.'
            elif kind in ('odbicie osiowe', 'odbicie z poślizgiem'):
                # Project the translation onto the direction fixed by the linear reflection.
                gx = ((1+m)*tx+n*ty)/2
                gy = (n*tx+(1-m)*ty)/2
                if 1-m or n:
                    axis = (1-m, -n, tx-gx)
                else:
                    axis = (-n, 1+m, ty-gy)
                a, b, c = axis
                parameters['axis'] = list(map(str,axis))
                parameters['glide_vector'] = [str(gx),str(gy)]
                formula += f' Oś odbicia: ({a})x + ({b})y = {c}.'
                if kind == 'odbicie z poślizgiem':
                    formula += f' Wektor poślizgu: ({gx}, {gy}).'
            elif kind == 'przesunięcie':
                parameters['vector'] = [str(tx),str(ty)]
                formula += f' Wektor przesunięcia: ({tx}, {ty}).'
            return dict(status='math_triangle_similarity',answer_language='pl',similar=True,
                        congruent=congruent,orientation_preserved=same_orientation,transform=transform,inverse_transform=inverse_transform,fixed_points=fixed_points,transformation_kind=kind,transformation_parameters=parameters,
                        answer=f'Trójkąty są podobne. Odpowiedniość wierzchołków: {mapping}. '
                               f'Kwadraty odpowiadających boków są w stosunku {ratio}. '
                               f'Skala od pierwszego do drugiego wynosi {scale}, a stosunek pól {ratio}. {relation} {direction}'+formula)
    return dict(status='math_triangle_similarity',answer_language='pl',similar=False,congruent=False,
                answer='Trójkąty nie są podobne. W żadnej kolejności wierzchołków wszystkie trzy pary boków nie mają wspólnej proporcji.')


def reply(root, text, language="pl"):
    if language != "pl":
        return None
    comparison = compare_triangles(text)
    if comparison is not None:
        return comparison
    geometry = triangle_coordinates(text)
    if geometry is not None:
        return geometry
    solved = improper_power(text)
    if solved is None:
        solved = adaptive_simpson(text)
    if solved is None:
        solved = smooth_simpson(text)
    if solved is None:
        solved = compare_quadrature_tolerance(text)
    if solved is None:
        solved = compare_quadrature(text)
    if solved is None:
        solved = simpson(text)
    if solved is None:
        solved = taylor_degree(text)
    if solved is None:
        solved = shifted_log_taylor(text)
    if solved is None:
        solved = taylor(text)
    if solved is None:
        solved = power_series(text)
    if solved is None:
        solved = circle_extrema(root, text)
    if solved is None:
        solved = formula_analysis(root, text)
    if solved is None:
        solved = integral_validation(root, text)
    if solved is None:
        solved = eigenvalues(text)
    if solved is None:
        solved = integral(root, text)
    if solved is None:
        solved = critical_points(root, text)
    if solved is not None:
        return solved
    clean = normalize(text).rstrip("?! .")
    match = QUESTION.fullmatch(clean)
    if not match:
        return None
    term = match[2].strip('„”"«» ')
    card = index(root).get(ALIASES.get(term, term))
    if card is None:
        return None
    answer = card["example"] if match[1].startswith(("podaj przykład", "przykład")) else (
        card["definition"] + "\n\nPrzykład. " + card["example"]
    )
    return {
        "status":"definition",
        "answer":answer,
        "answer_language":language,
        "definition_language":language,
        "answer_method":"shared_mathematical_reference",
        "evidence":[{"source":"local_mathematics_reference","term":card["term"],"curriculum_year":card["year"]}],
    }








