"""Act + requested object + arguments, before choosing an execution tool.

Explicit decision contract; not a newly trained neural classifier. The same
topic can be a reference question, capability question or execution request.
"""
import json,re,unicodedata

def fold(text):
    return ''.join(c for c in unicodedata.normalize('NFKD',text.casefold().replace('ł','l')) if not unicodedata.combining(c))

def identify(text):
    raw=text.strip();t=fold(raw).rstrip('?.! ')
    if re.match(r'^(?:przeczytaj|read|powtorz|repeat|zacytuj|stresc|summarise|summarize)\s*:',t):return None
    ability=bool(re.match(r'^(?:(?:powiedz mi|chce wiedziec|nie wiem)[,: ]+)?(?:czy\s+(?:ty\s+)?(?:umiesz|potrafisz|mozesz)|(?:can|could) you|are you able to)\b',t))
    information=bool(re.match(r'^(?:(?:prosze|please)\s+)?(?:podaj|pokaz|przypomnij|wypisz|wymien|wyjasnij|poprosze o|co to|co oznacza|czym jest|jak\w*\s+wyglad\w*|jak\w*\s+(?:zapisac|wyrazic)|jakie sa|jaki jest|wzor\w*|tozsamosc\w*|give|show|explain|what is|what are|remind)\b',t))
    identity=bool(re.search(r'(?:skrocon\w*\s+mnoz\w*|(?:binomial|algebraic) identit\w*|notable products|(?:kwadrat\w*\s+(?:sum\w*|roznic\w*)|roznic\w*\s+kwadrat\w*|szescian\w*\s+(?:sum\w*|roznic\w*)|(?:sum\w*|roznic\w*)\s+szescian\w*)|square of (?:the )?(?:sum|difference)|difference of squares)',t))
    topic='algebraic_identity' if identity else 'function_plot' if re.search(r'\b(?:wykres\w*|plot|graph)\b',t) else 'matrix_product' if re.search(r'\b(?:macierz\w*|matrices|matrix)\b',t) and re.search(r'\b(?:mnoz\w*|pomnoz\w*|iloczyn\w*|multiply|multiplication|product)\b',t) else None
    if topic is None:return None
    if topic=='matrix_product' and re.search(r'odwrotn\w*|inverse',t):return None
    if re.match(r'^(?:nie\s+(?:rysuj|podawaj|mnoz|pomnoz)|do not\s+(?:plot|draw|multiply|give))\b',t):act='decline_execution'
    elif ability:act='ask_capability'
    elif information:act='request_reference'
    elif re.match(r'^(?:(?:prosze|please)\s+)?(?:narysuj|rysuj|wykres|plot|draw|pomnoz|mnoz|multiply|oblicz)\b',t):act='request_execution'
    else:return None
    return dict(schema='tsi.request_decision/1',act=act,topic=topic,
        method='explicit_act_object_argument_contract',execution_started=False)

IDENTITIES=[
 ('square_sum','(a + b)^2','a^2 + 2*a*b + b^2'),
 ('square_difference','(a - b)^2','a^2 - 2*a*b + b^2'),
 ('difference_squares','a^2 - b^2','(a - b)*(a + b)'),
 ('cube_sum','(a + b)^3','a^3 + 3*a^2*b + 3*a*b^2 + b^3'),
 ('cube_difference','(a - b)^3','a^3 - 3*a^2*b + 3*a*b^2 - b^3'),
 ('sum_cubes','a^3 + b^3','(a + b)*(a^2 - a*b + b^2)'),
 ('difference_cubes','a^3 - b^3','(a - b)*(a^2 + a*b + b^2)')]

def formulae(text):
    t=fold(text)
    patterns=[('square_sum',r'kwadrat\w*\s+sum\w*|square of (?:the )?sum'),
      ('square_difference',r'kwadrat\w*\s+roznic\w*|square of (?:the )?difference'),
      ('difference_squares',r'roznic\w*\s+kwadrat\w*|difference of squares'),
      ('cube_sum',r'szescian\w*\s+sum\w*'),('cube_difference',r'szescian\w*\s+roznic\w*'),
      ('sum_cubes',r'sum\w*\s+szescian\w*'),('difference_cubes',r'roznic\w*\s+szescian\w*')]
    ids={key for key,pattern in patterns if re.search(pattern,t)}
    rows=[r for r in IDENTITIES if r[0] in ids] if ids else IDENTITIES if re.search(r'wszystk|all\b',t) else IDENTITIES[:3]
    import sympy as s
    a,b=s.symbols('a b',commutative=True)
    for _,left,right in rows:
        if s.expand(s.sympify(left.replace('^','**'),locals={'a':a,'b':b})-s.sympify(right.replace('^','**'),locals={'a':a,'b':b}))!=0:
            raise ValueError('Identity failed exact symbolic verification')
    return [dict(id=key,left=left,right=right) for key,left,right in rows]

def plot_expression(text):
    match=re.search(r'(?i)\b(?:wykres\w*|plot|graph)\b\s*(?:(?:funkcj\w*|function|of)\s*)?:?\s*(.*?)\s*[?.!]?$' ,text)
    if not match:return None
    expression=match[1].strip().rstrip('?.! ')
    expression=re.sub(r'(?i)^(?:funkcj\w*|function|of)\s*','',expression)
    expression=re.sub(r'(?i)^(?:y|f\(x\))\s*=\s*','',expression)
    if not expression:return None
    from symbolic_functions import parse
    body=re.split(r'\s+od\s+',expression,maxsplit=1)[0]
    try:parsed=parse(body)
    except ValueError:return None
    if set(parsed[2])-{'x'}:return None
    bounds=re.split(r'\s+od\s+',expression,maxsplit=1)
    return parsed[0]+(' od '+bounds[1] if len(bounds)>1 else '')

def route(app,text,data,session):
    frame=identify(text);en=data.get('response_language')=='en'
    if frame is None:
        pending=app.store.state(session,'request_contract_v1') or {}
        if pending.get('topic')=='function_plot':
            if re.match(r'(?i)^(?:przeczytaj|read|powtórz|repeat|zapamiętaj|oblicz|co\s+|dlaczego|czy\s+)',text.strip()):
                app.store.state(session,'request_contract_v1',{});return None
            from symbolic_functions import parse
            try:
                parsed=parse(re.sub(r'(?i)^y\s*=\s*','',text.strip()))
                expression=parsed[0]
                if set(parsed[2])-{'x'} or pending.get('soft') and 'x' not in parsed[2]:return None
            except ValueError:
                app.store.state(session,'request_contract_v1',{});return None
            frame=dict(schema='tsi.request_decision/1',act='request_execution',topic='function_plot',method='confirmed_plot_expression_followup',execution_started=False)
        else:return None
    else:expression=plot_expression(text) if frame['topic']=='function_plot' else None
    topic,act=frame['topic'],frame['act']
    if data.get('use_material') and act=='request_reference':return None
    app.store.state(session,'request_contract_v1',{})
    old_source=app.store.state(session,'source_generator_v3') or {}
    if old_source:app.store.state(session,'source_generator_v3',dict(old_source,focus_text=None))
    if act=='decline_execution':
        app.store.state(session,'request_contract_v1',{})
        return dict(status='cancelled',answer='I have not started the operation.' if en else 'Nie uruchomiłem działania.',answer_language='en' if en else 'pl',request_decision=frame)
    if topic=='algebraic_identity':
        rows=formulae(text)
        answer='\n'.join(row['left'].replace('*','·')+' = '+row['right'].replace('*','·') for row in rows)
        return dict(status='mathematical_reference',answer=answer,answer_language='en' if en else 'pl',formulae=rows,
            request_decision=frame,answer_method='symbolically_verified_identity_catalog',
            execution_record=dict(schema='tsi.symbolic_reference/1',all_identities_verified=True,domain='commutative scalar algebra'))
    if topic=='function_plot':
        if expression and act in ('request_execution','ask_capability','request_reference'):
            frame['surface_act']=act;frame['act']='request_execution'
            result=app.worker(dict(operation='scientific',command='plot '+expression));frame.update(execution_started=True,expression=expression)
            result['request_decision']=frame;app.store.state(session,'request_contract_v1',{});return result
        app.store.state(session,'request_contract_v1',dict(topic=topic,soft=act=='ask_capability'))
        if act=='ask_capability':
            installed=(app.root/'modules/tsi_scientific.py').is_file()
            return dict(status='capability_answer',answer=('Yes. I can plot a function of x. Give its formula, e.g. y=x^2, and optionally an x interval.' if en else
                'Tak. Mogę narysować wykres funkcji zmiennej x. Podaj wzór, np. y=x², i opcjonalnie przedział x.') if installed else ('The local plotting tool is unavailable.' if en else 'Lokalne narzędzie wykresów nie jest dostępne.'),
                answer_language='en' if en else 'pl',request_decision=frame,capability=dict(id=topic,configured=installed,required_inputs=['expression']))
        return dict(status='needs_clarification',answer='Give the function to plot, e.g. x^2.' if en else 'Podaj wzór funkcji do narysowania, np. x².',request_decision=frame,missing=['expression'])
    if topic=='matrix_product':
        if act=='ask_capability':
            return dict(status='capability_answer',answer='Yes. I can multiply matrices with compatible dimensions. Supply matrices A and B.' if en else 'Tak. Mogę mnożyć macierze o zgodnych wymiarach. Podaj macierze A i B.',request_decision=frame)
        if act=='request_reference':
            return dict(status='mathematical_reference',answer='For A of size m×n and B of size n×p, the product has size m×p: (AB)ᵢⱼ = Σₖ aᵢₖbₖⱼ.' if en else 'Dla A o wymiarach m×n i B o wymiarach n×p iloczyn ma wymiary m×p: (AB)ᵢⱼ = Σₖ aᵢₖbₖⱼ.',request_decision=frame)
        context=data.get('task_context') or {}
        if isinstance(context,dict):context=context.get('request',context)
        if not isinstance(context,dict):context={}
        if ':' in text:
            try:
                supplied=json.loads(text.split(':',1)[1])
                if isinstance(supplied,dict):context=supplied
            except ValueError:pass
        if 'a' in context and 'b' in context:
            from tsi_shared.goal_tools import ensure_math
            ensure_math()
            from academic import matrices
            result=matrices(dict(a=context['a'],b=context['b'],operation='multiply'))
            frame['execution_started']=True
            return dict(result,answer=json.dumps(result['result'],ensure_ascii=False),request_decision=frame,
                execution_record=dict(schema='tsi.matrix_calculation/1',operation='multiply'))
        return dict(status='needs_clarification',answer='Supply matrices A and B, e.g. two arrays of rows.' if en else 'Podaj macierze A i B, np. dwie tablice wierszy.',request_decision=frame,missing=['matrix_a','matrix_b'])
    return None
