"""Bounded TSI -> A,b -> ideal statevector VQLS prototype.

No QPU, shot-based cost circuit, BCOW, Carleman or speedup claim.
The variational optimizer never receives the classical solution.
"""
import ast
import hashlib
import json
import math
import time
from pathlib import Path
import numpy as np
import sympy as s
from scipy.optimize import minimize

MAX_DIMENSION=4
MAX_CONDITION=10000.
TOLERANCE=1e-6

def expression(text,symbols):
    if not isinstance(text,str) or not 0<len(text)<=256:raise ValueError('Wyrażenie musi mieć od 1 do 256 znaków.')
    tree=ast.parse(text.replace('^','**'),mode='eval')
    if sum(1 for _ in ast.walk(tree))>80:raise ValueError('Za złożone wyrażenie.')
    def visit(n,depth=0):
        if depth>16:raise ValueError('Za głębokie wyrażenie.')
        if isinstance(n,ast.Constant) and type(n.value) in (int,float) and math.isfinite(n.value) and abs(n.value)<=1e12:return s.Rational(str(n.value))
        if isinstance(n,ast.Name) and n.id in symbols:return symbols[n.id]
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.UAdd,ast.USub)):
            v=visit(n.operand,depth+1);return -v if isinstance(n.op,ast.USub) else v
        if isinstance(n,ast.BinOp):
            a,b=visit(n.left,depth+1),visit(n.right,depth+1)
            if isinstance(n.op,ast.Add):return a+b
            if isinstance(n.op,ast.Sub):return a-b
            if isinstance(n.op,ast.Mult):return a*b
            if isinstance(n.op,ast.Div):
                if b==0:raise ValueError('Dzielenie przez zero.')
                return a/b
            if isinstance(n.op,ast.Pow) and b.is_Integer and 0<=b<=6:return a**b
        raise ValueError('Dozwolone są liczby, zadeklarowane niewiadome, nawiasy i działania + − * / ^.')
    value=visit(tree.body)
    if value.has(s.zoo,s.oo,-s.oo,s.nan):raise ValueError('Wyrażenie nie jest skończone.')
    return value

def extract(request):
    model=None
    if 'equations' in request:
        equations=request['equations'];names=request.get('variables',['x','y']);origin='explicit_equations'
    else:
        text=request.get('description','')
        if not isinstance(text,str) or not 1<=len(text.strip())<=1000:raise ValueError('Podaj treść zadania do 1000 znaków.')
        from equation_commands import run as command
        from semantic_reader import run as read
        from text_model import formulate
        model=command(text)
        if model is None:model=read(text)
        if model is None:model=formulate(text)
        equations=model.get('equations',[]);names=list(model.get('variables',{}));origin='tsi_recognized_model'
        if not equations:raise ValueError('Czytnik nie udostępnił pełnego układu równań dla tej treści.')
    if not isinstance(equations,list) or not 1<=len(equations)<=4 or any(not isinstance(e,str) for e in equations):raise ValueError('Podaj od 1 do 4 równań.')
    if not isinstance(names,list) or not 1<=len(names)<=4 or any(not isinstance(n,str) or not n.isidentifier() or len(n)>20 for n in names) or len(set(names))!=len(names):raise ValueError('Podaj od 1 do 4 różnych nazw niewiadomych.')
    symbols={n:s.Symbol(n,real=True) for n in names};residuals=[];nonlinear=[]
    for eq in equations:
        if eq.count('=')!=1:raise ValueError('Każde równanie musi mieć jeden znak =.')
        left,right=eq.split('=');lhs,rhs=expression(left.strip(),symbols),expression(right.strip(),symbols)
        original=lhs-rhs
        # Reject variable denominators even if algebraic cancellation hides the domain hole.
        def has_variable_denominator(text):
            tree=ast.parse(text.replace('^','**'),mode='eval')
            return any(isinstance(n,ast.BinOp) and isinstance(n.op,ast.Div) and any(isinstance(v,ast.Name) for v in ast.walk(n.right)) for n in ast.walk(tree))
        if has_variable_denominator(left.strip()) or has_variable_denominator(right.strip()):nonlinear.append(eq)
        try:
            if s.Poly(original,*symbols.values()).total_degree()>1:nonlinear.append(eq)
        except s.PolynomialError:nonlinear.append(eq)
        residuals.append(original)
    if nonlinear:return {'status':'nonlinear','reason':'To nie jest układ liniowy. Nie zastępuję iloczynów niewiadomych nowymi niezależnymi zmiennymi ani nie usuwam ograniczeń mianownika.','nonlinear_equations':list(dict.fromkeys(nonlinear)),'equations':equations,'origin':origin}
    A,b=s.linear_eq_to_matrix(residuals,list(symbols.values()))
    if A.rows!=A.cols:return {'status':'unsupported_shape','reason':'Prototyp wymaga tylu niezależnych równań, ile niewiadomych. Układ prostokątny nie jest automatycznie zamieniany na równania normalne.','shape':[A.rows,A.cols]}
    return {'A':A,'b':b,'symbols':symbols,'residuals':residuals,'equations':equations,'model':model,'origin':origin}

def circuit(theta,qubits):
    """Three real RY layers with alternating CNOTs, little-endian wires."""
    state=np.zeros(2**qubits);state[0]=1.;at=0
    for layer in range(3):
        for q in range(qubits):
            c,t=math.cos(theta[at]/2),math.sin(theta[at]/2);at+=1
            for i in range(len(state)):
                if not(i>>q)&1:
                    j=i|(1<<q);a,b=state[i],state[j];state[i]=c*a-t*b;state[j]=t*a+c*b
        if qubits==2:
            control,target=(0,1) if layer%2==0 else (1,0)
            for i in range(len(state)):
                if (i>>control)&1 and not(i>>target)&1:
                    j=i|(1<<target);state[i],state[j]=state[j],state[i]
    return state

def variational(A,b,seed=17):
    """Exact statevector global VQLS cost; no quantum measurement simulation."""
    size=1<<(max(2,A.shape[0])-1).bit_length();padded=np.eye(size)*np.linalg.norm(A,2);padded[:len(b),:len(b)]=A
    rhs=np.zeros(size);rhs[:len(b)]=b
    # Scaling cancels in the direction cost and improves numerical conditioning.
    norm=np.linalg.norm(rhs);unit=rhs/norm;matrix=padded/np.linalg.norm(padded,2)
    qubits=int(math.log2(size));calls=0;rng=np.random.default_rng(seed);best=None;attempts=[]
    def cost(theta):
        nonlocal calls
        calls+=1;v=matrix@circuit(theta,qubits);square=float(v@v)
        return max(0.,1-float(unit@v)**2/square) if square>1e-30 else 1.
    for attempt in range(4):
        initial=rng.uniform(-math.pi,math.pi,3*qubits)
        fit=minimize(cost,initial,method='BFGS',options={'gtol':1e-10,'maxiter':250})
        psi=circuit(fit.x,qubits);v=padded@psi;scale=float(v@rhs)/float(v@v);candidate=scale*psi
        residual=float(np.linalg.norm(padded@candidate-rhs)/norm)
        attempts.append({'attempt':attempt+1,'iterations':int(fit.nit),'cost':float(cost(fit.x)),'relative_residual':residual})
        if best is None or residual<best['relative_residual']:
            best={'candidate':candidate[:len(b)].tolist(),'state':psi.tolist(),'scale':scale,'relative_residual':residual,'cost':float(cost(fit.x)),'parameters':fit.x.tolist()}
        if residual<=TOLERANCE:break
    return best|{'qubits':qubits,'padded_dimension':size,'evaluations':calls,'attempts':attempts,'gates':'3 layers of RY; alternating CNOT for two qubits','backend':'ideal_numpy_statevector','cost_evaluation':'exact classical matrix-vector product; no Hadamard-test circuit','shots':0,'seed':seed}

def run(request):
    if not isinstance(request,dict):raise ValueError('Wymagany obiekt żądania.')
    start=time.perf_counter();data=extract(request)
    base={'schema':'tsi.quantum_linear/1','implementation_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'numpy_version':np.__version__,'hardware_used':False,'experimental':True,'scope':'VQLS-like ideal statevector prototype; 1–4 real unknowns. No QPU, BCOW, Carleman, measurement readout or speedup claim. Classical values recovered from full simulator amplitudes, not measurements.','source':'https://arxiv.org/abs/1909.05820'}
    if 'A' not in data:return base|data
    A,b=data['A'],data['b'];names=list(data['symbols']);rank=A.rank();augmented=A.row_join(b).rank()
    linear={'A':[[str(v) for v in row] for row in A.tolist()],'b':[str(v) for v in b],'variables':names,'equations':data['equations'],'origin':data['origin'],'rank':rank,'augmented_rank':augmented}
    linear['sha256']=hashlib.sha256(json.dumps(linear,sort_keys=True,ensure_ascii=True).encode()).hexdigest()
    result=base|{'linear_system':linear}
    if augmented>rank:return result|{'status':'inconsistent','reason':'Układ sprzeczny: rząd macierzy rozszerzonej jest większy niż rząd A.'}
    if rank<A.cols:return result|{'status':'singular','reason':'Układ nie wyznacza jednego rozwiązania; nie uruchamiam VQLS.'}
    classical_start=time.perf_counter();exact=A.inv()*b;classical_time=time.perf_counter()-classical_start
    exact_map=dict(zip(data['symbols'].values(),exact));exact_checks=[str(s.simplify(eq.subs(exact_map))) for eq in data['residuals']]
    result['classical']={'solution':dict(zip(names,map(str,exact))),'original_residuals':exact_checks,'seconds':classical_time}
    model=data['model']
    if model and model.get('status') not in ('modeled','solved'):
        return result|{'status':'domain_rejected','reason':'Czytnik nie potwierdził rozwiązania w dziedzinie zadania. Nie uznaję samego A·x=b za wystarczające.','reader_status':model.get('status')}
    numeric_A=np.array(A.tolist(),dtype=float);numeric_b=np.array(b,dtype=float).ravel()
    condition=float(np.linalg.cond(numeric_A));result['condition_number']=condition
    if not math.isfinite(condition) or condition>MAX_CONDITION:return result|{'status':'ill_conditioned','reason':'Uwarunkowanie przekracza limit prototypu (10000).'}
    if np.linalg.norm(numeric_b)==0:return result|{'status':'zero_rhs','reason':'b=0: rozwiązanie zerowe wyznaczono klasycznie; zera nie można zakodować jako znormalizowanego stanu |b⟩.','quantum_skipped':True}
    quantum_start=time.perf_counter();quantum=variational(numeric_A,numeric_b);quantum['seconds']=time.perf_counter()-quantum_start
    candidate=np.array(quantum['candidate']);original=[float(eq.subs(dict(zip(data['symbols'].values(),candidate)))) for eq in data['residuals']]
    baseline=np.array(exact,dtype=float).ravel();relative_error=float(np.linalg.norm(candidate-baseline)/max(np.linalg.norm(baseline),1e-30))
    domain_matches=True
    if model and model.get('solutions'):
        domain_matches=any(all(n in sol and abs(candidate[i]-float(s.Rational(sol[n])))<=TOLERANCE*max(1.,abs(float(s.Rational(sol[n])))) for i,n in enumerate(names)) for sol in model['solutions'])
    accepted=quantum['relative_residual']<=TOLERANCE and relative_error<=TOLERANCE and domain_matches
    return result|{'status':'verified' if accepted else 'not_converged','vqls':quantum,'verification':{'accepted':accepted,'original_residuals':original,'relative_solution_error':relative_error,'reader_domain_matches':domain_matches,'tolerance':TOLERANCE,'classical_solution_used_by_optimizer':False},'seconds_total':time.perf_counter()-start}

if __name__=='__main__':
    import sys
    try:print(json.dumps(run(json.load(sys.stdin)),ensure_ascii=True,allow_nan=False))
    except (ValueError,TypeError,SyntaxError,KeyError,OverflowError) as error:print(json.dumps({'status':'invalid_input','reason':str(error)},ensure_ascii=True))
