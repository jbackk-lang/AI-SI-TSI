"""Present the formal analysis engine's result in the ordinary calculation panel."""
from physical_units import plain
from workspace_fast import GOALS

def run(request, analyze):
    instruction=plain(request.get('instruction','')).strip(' .?!')
    goal=GOALS.get(instruction) or {
        'solve the equation and plot the graph':'solve_plot',
        'solve the equation and draw the graph':'solve_plot',
        'solve the equation':'solve','solve equation':'solve',
        'plot the function':'plot','draw the graph of the function':'plot',
    }.get(instruction)
    if goal is None:return None
    # Explicit mathematical requests need a domain-aware solver, not a second
    # learned interpretation of an already explicit formula and operation.
    study=analyze({**request,'learned_signal':False})
    if study.get('status') not in ('ok','partial'):raise ValueError(study.get('error') or 'Nie zakończono analizy wzoru.')
    english=request.get('language')=='en'
    tr=lambda pl,en:en if english else pl
    roots=(study.get('exact_roots') if study.get('exact_roots') is not None else study.get('roots',[])) if goal!='plot' else []
    domain_row=next((r for r in study.get('rows',[]) if r.get('label') in ('Dziedzina oryginalnego zapisu','Domain of original expression')),None)
    domain=domain_row['value'] if domain_row else study.get('domain','')
    proof='D = '+domain+'. '
    if goal=='plot':proof+=tr('Wykres zachowuje wykluczenia z dziedziny.','The plot preserves domain exclusions.')
    elif study.get('function')=='0':proof+=tr('Równanie jest spełnione przez każdy element dziedziny D.','Every element of domain D satisfies the equation.')
    elif study.get('solution_set')=='EmptySet':proof+=tr('Brak rozwiązań rzeczywistych w dziedzinie.','No real solutions in the domain.')
    elif study.get('method')=='elementary_function_study':proof+=tr('Zbiór rozwiązań w całej dziedzinie: ','Solution set over the whole domain: ')+study.get('solution_set','')+'. '+tr('Wykres i jego widoczne zera dotyczą wybranego przedziału.','The plot and its visible zeros cover the selected interval.')
    else:proof+=tr('Rozwiązania sprawdzono z wykluczeniami i przez podstawienie.','Solutions checked against exclusions and by substitution.')
    curve=next((c for c in study.get('curves',[]) if c.get('role')=='function'),None)
    raw=request.get('expression','')
    return dict(status=tr('Wykonano','Completed') if study['status']=='ok' else tr('Wynik częściowy','Partial result'),intent={
        'solve':tr('Rozwiązanie równania','Equation solution'),
        'solve_plot':tr('Rozwiązanie i wykres','Solution and plot'),
        'plot':tr('Sam wykres','Plot only')}[goal],
        equation=raw+(' = 0' if goal!='plot' and '=' not in raw else ''),
        solutions=roots,solution_set=study.get('solution_set') if goal!='plot' else None,
        solution_label='x ∈ D' if goal!='plot' and study.get('function')=='0' and study.get('solution_set')!='Reals' else None,
        points=curve.get('points',[]) if curve and goal!='solve' else [],
        proof=proof,method='exact_analysis_workspace',
        source=tr('Obliczenie i wykres z silnika analizy matematycznej.','Calculation and plot from the mathematical analysis engine.'),
        analysis_summary={k:study.get(k) for k in ('domain','solution_set','checks','discontinuities','asymptote','notes')})
