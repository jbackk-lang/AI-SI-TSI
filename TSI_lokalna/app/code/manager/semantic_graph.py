"""Shared intermediate representation and bounded exact execution.

Only compiler-created SymPy expressions enter this module, never user eval.
"""
import sympy as s
from sympy.solvers.solveset import NonlinearError

class Graph:
    def __init__(self,text,family,unit='number'):
        self.text=text;self.family=family;self.unit=unit
        self.quantities={};self.relations=[];self.conditions=[];self.targets=[];self.evidence=[];self.issues=[];self.objective=None
    def quantity(self,key,label,domain='real',unit=None,value=None):
        if key in self.quantities:raise ValueError('Duplicate semantic quantity')
        if domain not in ('real','positive','nonnegative','positive_integer'):raise ValueError('Unknown quantity domain')
        symbol=s.Symbol(key,real=True)
        self.quantities[key]={'symbol':symbol,'label':label,'domain':domain,'unit':unit or self.unit,'value':value}
        return symbol
    def equation(self,label,residual):
        if len(self.relations)>=12:raise ValueError('Too many relations')
        expression=s.sympify(residual)
        known={v['symbol'] for v in self.quantities.values()}
        if expression.free_symbols-known:raise ValueError('Undeclared symbol in semantic relation')
        self.relations.append((label,expression))
    def condition(self,label,predicate):self.conditions.append((label,predicate))
    def snapshot(self):
        return {'schema':'tsi.semantic_graph/1','family':self.family,
          'quantities':[{'id':key,'label':q['label'],'domain':q['domain'],'unit':q['unit'],'given':str(q['value']) if q['value'] is not None else None} for key,q in self.quantities.items()],
          'relations':[{'label':label,'residual':str(eq),'equation':str(eq)+' = 0'} for label,eq in self.relations],
          'conditions':[{'label':label,'predicate':str(predicate)} for label,predicate in self.conditions],
          'targets':self.targets,'evidence':self.evidence,'unrecognized':self.issues,
          'objective':{key:str(value) for key,value in self.objective.items()} if self.objective else None}
    def base(self):
        return {'input':self.text,'task_kind':'semantic_graph','family':self.family,'method':'compositional_semantic_graph',
          'variables':{key:q['label'] for key,q in self.quantities.items()},'unit':self.unit,'domain':'real',
          'equations':[str(eq)+' = 0' for _,eq in self.relations],
          'relation_matrix':[{'label':label,'value':'','equation':str(eq)+' = 0'} for label,eq in self.relations],
          'semantic_graph':self.snapshot(),'solutions':[],'verified':False,'learned_language_model':False,
          'execution_path':{'reader':'semantic_graph_compiler','solver':'exact_symbolic_relations','original_neural_core_used':False}}
    def admissible(self,mapping):
        checks=[]
        for key,q in self.quantities.items():
            value=s.simplify(q['symbol'].subs(mapping))
            if value.free_symbols:return False,[{'condition':key,'reason':'unresolved quantity'}]
            valid=value.is_real is True
            if q['domain'] in ('positive','positive_integer'):valid=valid and value.is_positive is True
            if q['domain']=='nonnegative':valid=valid and value.is_nonnegative is True
            if q['domain']=='positive_integer':valid=valid and value.is_integer is True
            checks.append({'condition':q['label']+' ∈ '+q['domain'],'passed':bool(valid)})
        for label,predicate in self.conditions:
            test=s.simplify(predicate.subs(mapping)) if hasattr(predicate,'subs') else predicate
            checks.append({'condition':label,'passed':test==s.true})
        return all(c['passed'] for c in checks),checks
    def solve(self):
        base=self.base()
        if self.issues:return base|{'status':'needs_clarification','reason':'Nie rozpoznano całej treści. Wskazane fragmenty wymagają doprecyzowania.','issues':self.issues}
        if self.objective:return self.optimize()
        if not self.targets or set(self.targets)-set(self.quantities):return base|{'status':'needs_clarification','reason':'Wskaż szukaną wielkość.'}
        if len(self.quantities)>8:raise ValueError('Za dużo wielkości w jednym modelu.')
        given={q['symbol']:s.sympify(q['value']) for q in self.quantities.values() if q['value'] is not None}
        unknown=[q['symbol'] for q in self.quantities.values() if q['value'] is None]
        # Propagate uniquely determined linear quantities before a coupled solve.
        # This allows formulas such as cone radius -> height -> volume without
        # asking a general multivariate nonlinear solver to guess a branch.
        for _ in range(len(unknown)):
            changed=False
            for _,eq in self.relations:
                reduced_eq=s.simplify(eq.subs(given))
                free=list(reduced_eq.free_symbols)
                if len(free)!=1:continue
                try:poly=s.Poly(reduced_eq,free[0])
                except s.PolynomialError:continue
                if poly.degree()==1:
                    given[free[0]]=s.cancel(-poly.nth(0)/poly.nth(1));changed=True
            if not changed:break
        unknown=[var for var in unknown if var not in given]
        reduced=[s.simplify(eq.subs(given)) for _,eq in self.relations]
        if any(not eq.free_symbols and eq!=0 for eq in reduced):return base|{'status':'inconsistent','reason':'Podane relacje są sprzeczne.'}
        nonzero=[eq for eq in reduced if eq!=0]
        if not nonzero and unknown:return base|{'status':'needs_clarification','reason':'Brak niezależnych relacji wyznaczających niewiadome.'}
        if not unknown:candidates=[{}]
        else:
            try:
                matrix,rhs=s.linear_eq_to_matrix(nonzero,unknown)
                linear=s.linsolve((matrix,rhs),unknown)
                candidates=[dict(zip(unknown,row)) for row in linear]
            except NonlinearError:
                if len(unknown)>1 or max(s.Poly(eq,*unknown).total_degree() for eq in nonzero)>6:
                    return base|{'status':'needs_clarification','reason':'Ten model nieliniowy wykracza poza sprawdzony zakres solvera.'}
                candidates=s.solve(nonzero,unknown,dict=True)
        solutions=[];proofs=[];rejected=[];unresolved=False
        for candidate in candidates:
            mapping=given|candidate
            if any(s.simplify(q['symbol'].subs(mapping)).free_symbols for q in self.quantities.values()):unresolved=True;continue
            allowed,conditions=self.admissible(mapping)
            residuals=[s.simplify(eq.subs(mapping)) for _,eq in self.relations]
            row={key:str(s.simplify(self.quantities[key]['symbol'].subs(mapping))) for key in self.targets}
            if not allowed or any(v!=0 for v in residuals):
                rejected.append({'solution':row,'reason':'Warunki dziedziny lub treści nie są spełnione.','checks':conditions});continue
            if row not in solutions:
                solutions.append(row);proofs.append({'solution':row,'residuals':[str(v) for v in residuals],'conditions':conditions})
        if unresolved:return base|{'status':'needs_clarification','reason':'Za mało niezależnych zależności. Podaj dodatkowy warunek dla: '+', '.join(str(v) for v in unknown)+'.'}
        return base|{'status':'modeled' if solutions else 'inconsistent','solutions':solutions,'verified':bool(solutions),
          'proof_checks':proofs,'rejected_solutions':rejected,
          'reason':'Zbudowano wspólny model relacji; sprawdzono równania oraz wszystkie odczytane warunki.' if solutions else 'Nie ma rozwiązania spełniającego wszystkie odczytane warunki.'}

    def optimize(self):
        from optimization import analyze
        base=self.base();x=self.objective['variable']
        given={q['symbol']:s.sympify(q['value']) for q in self.quantities.values() if q['value'] is not None}
        others=[q['symbol'] for q in self.quantities.values() if q['value'] is None and q['symbol']!=x]
        equations=[s.simplify(eq.subs(given)) for _,eq in self.relations]
        candidates=s.solve(equations,others,dict=True)
        if len(candidates)!=1:return base|{'status':'needs_clarification','reason':'Nie można jednoznacznie wyrazić pozostałych wielkości przez wskazaną zmienną.'}
        mapping=given|candidates[0]
        if any(s.simplify(eq.subs(mapping))!=0 for _,eq in self.relations):return base|{'status':'inconsistent','reason':'Podane relacje nie są zgodne z modelem funkcji.'}
        constraints=[]
        for q in self.quantities.values():
            value=s.simplify(q['symbol'].subs(mapping))
            if q['domain'] in ('positive','positive_integer'):constraints.append(value>0)
            if q['domain']=='nonnegative':constraints.append(value>=0)
            if q['domain']=='positive_integer':return base|{'status':'needs_clarification','reason':'Optymalizacja wymaga tu zmiennej rzeczywistej.'}
        constraints += [predicate.subs(mapping) for _,predicate in self.conditions]
        if any(item==s.false for item in constraints):return base|{'status':'inconsistent','reason':'Nie istnieje dopuszczalna dziedzina.'}
        domain=s.reduce_inequalities(constraints,x).as_set()
        if domain==s.EmptySet:return base|{'status':'inconsistent','reason':'Nie istnieje dopuszczalna dziedzina.'}
        if not isinstance(domain,s.Interval) or not(domain.start.is_finite and domain.end.is_finite) or domain.left_open!=domain.right_open:
            return base|{'status':'needs_clarification','reason':'Dziedzina optymalizacji wykracza poza obsługiwany pojedynczy, ograniczony przedział.'}
        function=s.expand(self.objective['expression'].subs(mapping))
        if function.free_symbols-{x} or s.Poly(function,x).degree()>3:
            return base|{'status':'needs_clarification','reason':'Funkcja celu wykracza poza wielomian stopnia do 3 jednej zmiennej.'}
        bindings={key:s.simplify(self.quantities[key]['symbol'].subs(mapping)) for key in self.targets}
        result=analyze(function,x,domain.start,domain.end,bool(domain.left_open),self.objective['direction'],bindings)
        checks=[]
        for row in result['solutions']:
            point=s.Rational(row[str(x)]);values={key:s.simplify(value.subs(x,point)) for key,value in mapping.items()}|{x:point}
            valid,proof=self.admissible(values)
            residuals=[s.simplify(eq.subs(values)) for _,eq in self.relations]
            if not valid or any(v!=0 for v in residuals):raise ValueError('Niezgodność optimum z modelem treści.')
            checks.append({'solution':row,'residuals':[str(v) for v in residuals],'conditions':proof})
        return base|{'status':'modeled' if result['attained'] else 'no_optimum','solutions':result['solutions'],
           'verified':True,'proof_checks':checks,'functional_model':{'name':self.objective['name'],'variable':str(x),'expression':str(function),
             'domain':str(domain),'domain_display':str(domain.start)+(' < ' if domain.left_open else ' ≤ ')+str(x)+(' < ' if domain.right_open else ' ≤ ')+str(domain.end),
             'direction':self.objective['direction'],'objective_unit':self.objective['unit']},
           'optimization':result,'reason':result.get('reason') or 'Wyznaczono wzór, dziedzinę i ekstremum; sprawdzono punkty stacjonarne oraz granice na brzegach dziedziny.'}
