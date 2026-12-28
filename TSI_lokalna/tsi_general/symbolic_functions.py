"""Safe, bounded multivariable function entry and explicit missing-value state."""
import ast
import re
import sympy as s

SYMBOLS={k:s.Symbol(k,real=True) for k in 'xyz'}
FUNCS={'sin':s.sin,'cos':s.cos,'tan':s.tan,'sqrt':s.sqrt,'log':s.log,'exp':s.exp,'abs':s.Abs}

def parse(source):
    text=source.strip().replace('^','**').replace('²','**2').replace('³','**3').replace('−','-').replace('×','*').replace('÷','/').replace('π','pi')
    text=re.sub(r'\b[X-Z]\b',lambda m:m[0].lower(),text)
    text=re.sub(r'(?<=\d)[XYZ]\b',lambda m:m[0].lower(),text)
    text=re.sub(r'(?<=\d),(?=\d)', '.',text)
    text=re.sub(r'(?<=[\d)])(?=[xyz(])','*',text)
    text=re.sub(r'(?<=[xyz])(?=\()', '*',text)
    if len(text)>200:raise ValueError('Expression limit: 200 characters.')
    try:tree=ast.parse(text,mode='eval')
    except SyntaxError as e:raise ValueError('Invalid expression at column '+str(e.offset or 1)+': '+str(e.msg)) from None
    if len(list(ast.walk(tree)))>64:raise ValueError('Expression is too complex.')
    names=set();conditions=[]
    def visit(n):
        if isinstance(n,ast.Constant) and type(n.value) in (int,float):
            v=s.Rational(str(n.value))
            if abs(v)>10**12:raise ValueError('Number is too large.')
            return v
        if isinstance(n,ast.Name):
            if n.id in SYMBOLS:names.add(n.id);return SYMBOLS[n.id]
            if n.id in ('pi','e'):return s.pi if n.id=='pi' else s.E
            raise ValueError('Unknown symbol: '+n.id)
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.USub,ast.UAdd)):
            v=visit(n.operand);return -v if isinstance(n.op,ast.USub) else v
        if isinstance(n,ast.BinOp):
            a,b=visit(n.left),visit(n.right)
            if isinstance(n.op,ast.Add):return a+b
            if isinstance(n.op,ast.Sub):return a-b
            if isinstance(n.op,ast.Mult):return a*b
            if isinstance(n.op,ast.Div):conditions.append(('nonzero',b));return a/b
            if isinstance(n.op,ast.Pow):
                if not b.is_Integer or abs(b)>12:raise ValueError('Use an integer power between -12 and 12.')
                if b<0:conditions.append(('nonzero',a))
                return a**b
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in FUNCS and len(n.args)==1 and not n.keywords:
            a=visit(n.args[0]);f=n.func.id
            if f in ('sqrt','log'):conditions.append(('positive' if f=='log' else 'nonnegative',a))
            return FUNCS[f](a)
        raise ValueError('Unsupported expression element: '+type(n).__name__)
    expr=visit(tree.body)
    return text,expr,sorted(names),conditions

def route(app,text,session,language='pl'):
    en=language=='en';state=app.store.state(session,'symbolic_function_v1') or {}
    match=re.fullmatch(r'(?is)(?:oblicz|policz|wyznacz|podaj|calculate|evaluate)\s+(?:funkcj[ęe]|function)\s*:?\s*(.+)',text)
    definition=re.fullmatch(r'(?is)f\(\s*([xyzXYZ\s,]+)\)\s*=\s*(.+)',text)
    assignment=re.fullmatch(r'\s*[xyzXYZ]\s*=.+',text,re.S)
    if not match and not definition and not (state and assignment):return None
    try:
        if match or definition:
            source=match[1] if match else definition[2]
            normalized,expr,names,conditions=parse(source)
            if definition and sorted(v.strip().lower() for v in definition[1].split(','))!=names:raise ValueError('Declared variables do not match the expression.')
            state={'source':normalized,'values':{}};app.store.state(session,'symbolic_function_v1',state)
        else:
            normalized,expr,names,conditions=parse(state['source'])
            fields=re.split(r'\s*;\s*|\s*,\s*(?=[xyzXYZ]\s*=)|\s+(?=[xyzXYZ]\s*=)',text.strip())
            supplied={}
            for field in fields:
                m=re.fullmatch(r'([xyzXYZ])\s*=\s*([+-]?\d+(?:[.,]\d+)?(?:/[+-]?\d+)?)',field)
                if not m:raise ValueError('Use x=2; y=3 (decimal numbers or fractions).')
                key=m[1].lower()
                if key not in names:raise ValueError('Variable is not used: '+key)
                if key in supplied:raise ValueError('Variable supplied twice: '+key)
                value=s.Rational(m[2].replace(',','.'))
                if not value.is_finite or abs(value)>10**6:raise ValueError('Value must be finite and at most 1000000 in magnitude.')
                supplied[key]=str(value)
            state={**state,'values':{**state['values'],**supplied}}
        missing=[v for v in names if v not in state['values']]
        shown=str(expr).replace('**','^');label='f('+', '.join(names)+') = '+shown
        if missing:
            app.store.state(session,'symbolic_function_v1',state)
            answer=('Recognised '+label+'. To calculate a numeric value, provide: ' if en else 'Rozpoznano '+label+'. Aby obliczyć wartość liczbową, podaj: ')+', '.join(missing)+'. '+('For example: ' if en else 'Na przykład: ')+'; '.join(v+'='+str(i+2) for i,v in enumerate(missing))+'.'
            return dict(status='needs_clarification',answer=answer,answer_language=language,symbolic_function={'expression':str(expr),'variables':names,'missing_variables':missing,'values':state['values']})
        subs={SYMBOLS[k]:s.Rational(v) for k,v in state['values'].items()}
        for kind,condition in conditions:
            v=condition.subs(subs)
            if (kind=='nonzero' and v.is_zero is not False) or (kind=='positive' and v.is_positive is not True) or (kind=='nonnegative' and v.is_nonnegative is not True):raise ValueError('Values are outside the domain: '+str(condition)+' ('+kind+').')
        result=expr.subs(subs)
        if result.is_finite is not True or result.is_real is not True:raise ValueError('The value is not a finite real number.')
        app.store.state(session,'symbolic_function_v1',state)
        return dict(status='calculated',answer=label+'; '+', '.join(k+'='+v for k,v in state['values'].items())+' → '+str(result),answer_language=language,symbolic_function={'expression':str(expr),'variables':names,'values':state['values'],'exact_result':str(result),'domain_checked':True})
    except (ValueError,TypeError,ZeroDivisionError,OverflowError) as e:
        return dict(status='needs_clarification',answer=('Check the function or values: ' if en else 'Sprawdź wzór lub wartości: ')+str(e),answer_language=language,symbolic_function={'error':str(e)})
