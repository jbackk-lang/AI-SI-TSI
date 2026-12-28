"""Controlled Polish descriptions -> explicit equations; no learned NLP claim."""
from __future__ import annotations

import importlib.util
import re
import unicodedata
from pathlib import Path

import sympy as sp

NUMBER = r"-?\d{1,9}(?:[.,]\d{1,6})?"
FACTOR = rf"(?:{NUMBER}|dwa|trzy|cztery|piec)"
WORDS = {"dwa": 2, "trzy": 3, "cztery": 4, "piec": 5}
SUM = rf"(?:suma dwoch liczb wynosi|dwie liczby maja sume) (?P<total>{NUMBER})"
END = r"(?: (?:zapisz (?:wzor|rownania|uklad rownan|rownanie kwadratowe)|uloz (?:wzor|rownania)|oblicz liczby|oblicz dlugosci bokow|wyznacz boki|(?:wyznacz|znajdz)(?: obie| te)? liczby|ile kosztuje zeszyt))?"


def normalize(text):
    text = unicodedata.normalize("NFKD", text.lower().replace("ł", "l").replace("−", "-"))
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"(?<!\d)[.,;:!?]|[.,](?!\d)", " ", text)
    return " ".join(text.split())


def formulate(text):
    from geometry_questions import answer
    question=answer(text)
    if question is not None:return question
    from box_semantics import parse_box
    framed=parse_box(text)
    if framed is not None:return framed
    from optimization import formulate_optimization
    optimization=formulate_optimization(text)
    if optimization is not None:
        return optimization
    base = {"schema": "tsi.text_model/1", "method": "controlled_polish_grammar",
            "learned_language_model": False, "input": text,
            "semantic_limit": "Zgodnosc ze scisle obslugiwanym wzorcem; nie dowod rozumienia dowolnego opisu."}
    if not isinstance(text, str) or not text.strip() or len(text) > 1000:
        return base | {"status": "needs_input", "reason": "Podaj opis od 1 do 1000 znakow."}
    t = normalize(text)
    if "razy wieksz" in t or "razy mniejsz" in t:
        return base | {"status": "needs_clarification", "reason": "Podaj jednoznacznie: pierwsza = k * druga, albo pierwsza = druga + roznica."}
    patterns = [
        ("sum_difference", SUM + rf" pierwsza jest o (?P<difference>{NUMBER}) wieksza od drugiej"),
        ("sum_ratio", SUM + rf" pierwsza jest (?P<factor>{FACTOR}) razy tak duza jak druga"),
        ("rectangle", rf"prostokat ma obwod (?P<perimeter>{NUMBER}) (?P<unit>mm|cm|m) dlugosc jest o (?P<difference>{NUMBER}) (?P=unit) wieksza od szerokosci"),
        ("purchase", rf"kupiono (?P<count>{NUMBER}) jednakowe zeszyty i dlugopis za (?P<fixed>{NUMBER}) zl zaplacono (?P<total>{NUMBER}) zl"),
        ("rectangle_area", rf"(?:prostokat ma pole|pole prostokata wynosi|pole prostokata jest rowne) (?P<area>{NUMBER}) (?P<unit>mm|cm|m)(?:2|\^2) (?:dlugosc jest o|jeden bok jest o|jeden z bokow jest o) (?P<difference>{NUMBER}) (?P=unit) (?:wieksza od szerokosci|dluzszy od drugiego)"),
        ("rectangle_area", rf"jeden bok prostokata jest o (?P<difference>{NUMBER}) (?P<unit>mm|cm|m) dluzszy od drugiego pole wynosi (?P<area>{NUMBER}) (?P=unit)(?:2|\^2)"),
        ("sum_product", rf"suma dwoch liczb(?: rzeczywistych)? (?:wynosi|jest rowna) (?P<total>{NUMBER}) (?:ich iloczyn wynosi|a ich iloczyn jest rowny) (?P<product>{NUMBER})"),
        ("sum_product", rf"dwie liczby maja sume (?P<total>{NUMBER}) i iloczyn (?P<product>{NUMBER})"),
        ("consecutive_integer", rf"(?:iloczyn dwoch kolejnych liczb calkowitych wynosi|dwie kolejne liczby calkowite maja iloczyn) (?P<product>{NUMBER})"),
        ("consecutive_positive", rf"(?:iloczyn dwoch kolejnych dodatnich liczb calkowitych wynosi|dwie kolejne dodatnie liczby calkowite maja iloczyn) (?P<product>{NUMBER})"),
    ]
    found = [(kind, re.fullmatch(pattern + END, t)) for kind, pattern in patterns]
    matched = next(((kind, match) for kind, match in found if match), None)
    if matched is None:
        from number_relations import formulate as relational_formulate
        relational=relational_formulate(text)
        if relational is not None:return relational
        known = any(word in t for word in ("liczb", "prostokat", "zeszyt"))
        return base | {"status": "needs_clarification" if known else "unsupported",
                       "reason": "Opis nie pasuje do pelnego obslugiwanego wzorca. Brakujacych lub dodatkowych warunkow nie pomijam.",
                       "equations": []}
    kind, match = matched
    g = match.groupdict()
    values = {k: sp.Rational(str(WORDS[v] if v in WORDS else v).replace(",", ".")) for k,v in g.items() if k != "unit"}
    if values.get("difference", 0) < 0 or values.get("factor", 1) <= 0:
        return base | {"status":"inconsistent", "reason":"Wieksza o wymaga nieujemnej roznicy; proporcja wymaga dodatniego mnoznika."}
    x, y = sp.symbols("x y", real=True)
    domain = "real"
    reduction_index = 0
    if kind == "sum_difference":
        equations = [sp.Eq(x+y, values["total"], evaluate=False), sp.Eq(x-y, values["difference"], evaluate=False)]
        substitution, variable = {x:y+values["difference"]}, y
        names = {"x":"pierwsza liczba", "y":"druga liczba"}
    elif kind == "sum_ratio":
        equations = [sp.Eq(x+y, values["total"], evaluate=False), sp.Eq(x, values["factor"]*y, evaluate=False)]
        substitution, variable = {x:values["factor"]*y}, y
        names = {"x":"pierwsza liczba", "y":"druga liczba"}
    elif kind == "rectangle":
        equations = [sp.Eq(2*(x+y), values["perimeter"], evaluate=False), sp.Eq(x-y, values["difference"], evaluate=False)]
        substitution, variable = {x:y+values["difference"]}, y
        names, domain = {"x":"dlugosc", "y":"szerokosc"}, "positive_lengths"
    elif kind == "rectangle_area":
        equations = [sp.Eq(x*y, values["area"], evaluate=False), sp.Eq(x-y, values["difference"], evaluate=False)]
        substitution, variable = {x:y+values["difference"]}, y
        names, domain = {"x":"dlugosc", "y":"szerokosc"}, "positive_lengths"
    elif kind == "sum_product":
        equations = [sp.Eq(x+y, values["total"], evaluate=False), sp.Eq(x*y, values["product"], evaluate=False)]
        substitution, variable, reduction_index = {x:values["total"]-y}, y, 1
        names = {"x":"pierwsza liczba", "y":"druga liczba"}
    elif kind in ("consecutive_integer", "consecutive_positive"):
        equations = [sp.Eq(x*y, values["product"], evaluate=False), sp.Eq(y, x+1, evaluate=False)]
        substitution, variable = {y:x+1}, x
        names = {"x":"mniejsza liczba", "y":"wieksza liczba"}
        domain = "positive_integers" if kind=="consecutive_positive" else "integers"
    else:
        if values["count"] <= 0 or values["count"].q != 1 or values["fixed"] < 0 or values["total"] < 0:
            return base | {"status":"inconsistent", "reason":"Liczba przedmiotow musi byc dodatnia i calkowita, a koszty nieujemne."}
        equations = [sp.Eq(values["count"]*x+values["fixed"], values["total"], evaluate=False)]
        substitution, variable = {}, x
        names, domain = {"x":"cena jednego zeszytu w zl"}, "nonnegative_price"
    unknowns = [x,y] if len(names)==2 else [x]
    candidates = sp.solve(equations, unknowns, dict=True)
    solutions, checks, rejected = [], [], []
    for solution in candidates:
        if any(v.free_symbols for v in solution.values()) or len(solution) != len(unknowns):
            return base | {"status":"needs_clarification", "reason":"Warunki nie wyznaczaja jednoznacznie wszystkich niewiadomych."}
        if domain in ("integers", "positive_integers"):
            valid_domain = all(v.is_integer is True and (domain=="integers" or v>0) for v in solution.values())
        else:
            valid_domain = all(v>0 for v in solution.values()) if domain=="positive_lengths" else all(v>=0 for v in solution.values()) if domain=="nonnegative_price" else True
        residuals = [sp.simplify((eq.lhs-eq.rhs).subs(solution)) for eq in equations]
        if valid_domain and all(r==0 for r in residuals):
            solutions.append({str(k):str(v) for k,v in solution.items()})
            checks.append({"residuals":[str(r) for r in residuals], "domain_valid":True})
        else:
            reason = "Dlugosci musza byc dodatnie." if domain=="positive_lengths" else "Wymagane dodatnie liczby calkowite." if domain=="positive_integers" else "Wymagane liczby calkowite." if domain=="integers" else "Wynik nie spelnia dziedziny lub relacji."
            rejected.append({"solution":{str(k):str(v) for k,v in solution.items()}, "reason":reason})
    main_equation = equations[reduction_index]
    expression = sp.expand((main_equation.lhs-main_equation.rhs).subs(substitution))
    poly = sp.Poly(expression, variable)
    if poly.LC()<0:
        expression = -expression
        poly = sp.Poly(expression, variable)
    plain_variable = sp.Symbol(str(variable))
    algebraic_roots = sp.solve(expression.xreplace({variable:plain_variable}), plain_variable)
    result = base | {"status":"modeled" if solutions else "inconsistent", "family":kind,
        "variables":names, "domain":domain, "unit":g.get("unit", "zl" if kind=="purchase" else "number"),
        "givens":{k:str(v) for k,v in values.items()},
        "equations":[str(eq.lhs)+" = "+str(eq.rhs) for eq in equations],
        "reduced_expression":str(expression), "solve_variable":str(variable),
        "solutions":solutions, "substitution_checks":checks,
        "algebraic_roots":[str(r) for r in algebraic_roots], "rejected_solutions":rejected,
        "explanation":["Zdefiniowano niewiadome.", "Zapisano wszystkie warunki obslugiwanego wzorca.",
                       "Wyznaczono rozwiazanie i sprawdzono kazda zaleznosc oraz dziedzine."]}
    if not solutions:
        result["reason"] = "Warunki sa sprzeczne albo rozwiazanie narusza dziedzine zadania."
    if poly.degree()==2:
        a,b,c = poly.all_coeffs()
        result["quadratic"] = {"a":str(a), "b":str(b), "c":str(c),
                               "discriminant":str(sp.discriminant(expression,variable)),
                               "root_formula":"(-b ± sqrt(delta)) / (2*a)",
                               "real_roots":sum(r.is_real is True for r in algebraic_roots)}
        result["explanation"].insert(2, "Utworzono rownanie kwadratowe, obliczono delte i sprawdzono pierwiastki w dziedzinie zadania.")
        if not solutions and result["quadratic"]["real_roots"]==0:
            result["reason"] = "Delta jest ujemna: brak rozwiazan rzeczywistych."
        elif not solutions and domain in ("integers", "positive_integers"):
            result["reason"] = "Zaden pierwiastek nie daje wymaganych liczb calkowitych" + (" dodatnich." if domain=="positive_integers" else ".")
    return result


def run_story(text, output_directory, adapter_path=None):
    from equation_commands import run as equation_command
    explicit=equation_command(text)
    if explicit is not None:return explicit
    from semantic_reader import run as read_graph
    graph_result=read_graph(text)
    if graph_result is not None:return graph_result
    from semantic_balance import run as balance_reader
    balance=balance_reader(text)
    if balance is not None:return balance
    result = formulate(text)
    if result.get('task_kind')=='geometry_concepts':return result
    if result.get('status') in ('unsupported','needs_clarification','needs_input') and isinstance(text,str) and 1<=len(text)<=1000:
        from geometry_stories import run as geometry_story
        geometry=geometry_story({'text':text})
        frame=geometry.get('frame',{})
        if frame.get('shape') and (frame.get('givens') or frame.get('targets') or any(issue.get('field')=='table_layout' for issue in frame.get('issues',[]))):
            return dict(geometry,task_kind='geometry_quantities',input=text)
    # A bounded matrix fallback consumes the entire input; no guessed conditions.
    if result.get('status') in ('unsupported','needs_clarification','needs_input') and isinstance(text,str) and len(text)<=512:
        from semantic_matrix import run as matrix_run
        matrix=matrix_run({'mode':'auto','text':text})
        if matrix.get('rows'):
            return dict(matrix,task_kind='semantic_matrix',input=text)
        local_usage=Path(output_directory).resolve().is_relative_to(Path(__file__).resolve().parents[2]/'runtime')
        if local_usage and result.get('method')=='controlled_polish_grammar' and not result.get('family'):
            from continuous_learning import infer
            learned=infer(text)
            if learned:return dict(learned,task_kind='semantic_matrix',input=text)
    if result.get('task_kind')=='optimization':
        from optimization import validate_optimization
        return validate_optimization(result,output_directory,adapter_path)
    if result["status"] not in ("modeled", "inconsistent") or "reduced_expression" not in result:
        return result
    adapter_path = Path(adapter_path) if adapter_path else Path(__file__).resolve().parents[1]/"tsi_core"/"manager_math.py"
    spec = importlib.util.spec_from_file_location("tsi_story_math_adapter", adapter_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    tool = module.run_math_task({"id":"text-model", "task":"solve_equation",
        "expression":result["reduced_expression"], "variable":result["solve_variable"], "plot":False}, output_directory)
    result["validator"] = tool
    expected = [sp.sympify(s) for s in result["algebraic_roots"]]
    actual = [sp.sympify(s) for s in tool.get("tool_result",{}).get("solver",{}).get("solutions",[])]
    same_roots = len(expected)==len(actual) and all(any(sp.simplify(a-b)==0 for b in actual) for a in expected)
    result["validator_agrees"] = same_roots and tool["execution_status"]=="completed"
    result["validator_scope"] = "Porownanie pierwiastkow rownania przed filtrowaniem dziedziny; warunki tresci sprawdzane osobno."
    if not result["validator_agrees"]:
        result["status"] = "validation_failed"
    return result
