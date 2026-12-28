"""Panel adapter for learned formal ternary operators; normal chat remains unchanged."""
import re,json,hashlib
from pathlib import Path

def route(app,mode,text,data):
    if mode not in ('auto','core','logic'):return None
    explicit=re.match(r'^\s*(?:logika|logic)\s*:\s*',text,re.I)
    expression=text[explicit.end():] if explicit else text
    # Only a formal vocabulary is routed implicitly; prose retains its usual route.
    formal=bool(re.fullmatch(r'[TFU\s()∧∨¬→⇒↔<>\-A-Z]+',expression.upper()))
    tokens=re.findall(r'IMPLIES|EQUIV|AND|NOT|OR|[TFU()]',expression.upper())
    residue=re.sub(r'IMPLIES|EQUIV|AND|NOT|OR|[TFU()\s∧∨¬→⇒↔<>\-]','',expression.upper())
    if not explicit and mode!='logic' and not (formal and not residue and any(t in ('AND','OR','NOT','IMPLIES','EQUIV') for t in tokens) or formal and any(c in expression for c in '∧∨¬→⇒↔') or formal and '->' in expression):return None
    language=data.get('response_language','pl')
    import torch
    from learned_logic_kernel import LogicOperatorJoint
    if not hasattr(app,'_learned_logic'):
        folder=Path(app.root)/'artifacts/learned_logic'
        manifest=json.loads((folder/'active.json').read_text(encoding='utf-8'))
        blob=folder/'operators.pt'
        if hashlib.sha256(blob.read_bytes()).hexdigest()!=manifest['sha256']:raise ValueError('Logic model integrity check failed')
        model=LogicOperatorJoint();model.load_state_dict(torch.load(blob,map_location='cpu',weights_only=True),strict=True)
        app._learned_logic=model.eval()
    try:result=app._learned_logic.answer_logic(expression)
    except ValueError as error:
        message=str(error)
        if language=='pl':
            for a,b in [('Empty logical expression','Wpisz wyrażenie'),('Logical expression too long','Wyrażenie jest za długie'),('Unknown logical symbol at ','Nieznany znak na pozycji '),('Invalid logical expression','Sprawdź symbole i długość wyrażenia'),('Missing logical argument','Brakuje argumentu operatora'),('Missing closing parenthesis','Brakuje nawiasu zamykającego'),('Expected logical value','Oczekiwano wartości T, F lub U'),('Unexpected trailing logical token','Nadmiarowy symbol na końcu wyrażenia')]:message=message.replace(a,b)
        return {'status':'needs_clarification','answer':('Invalid logical expression: ' if language=='en' else 'Niepoprawne wyrażenie logiczne: ')+message,'answer_language':language,'learned_logic':{'error':str(error),'model':'ternary-operators-v1'}}
    names={'pl':{'T':'prawda','F':'fałsz','U':'nieznane'},'en':{'T':'true','F':'false','U':'unknown'}}
    value=result['text'];steps=[]
    for row in result['trace']:
        step=(f"NOT {row['left']}" if row['operator']=='NOT' else f"{row['left']} {row['operator']} {row['right']}")
        steps.append(f"{step} = {row['result']}")
    answer=f"{value} — {names[language][value]}"
    if steps:answer+='\n\n'+'\n'.join(f'{i+1}. {step}' for i,step in enumerate(steps))
    return {'status':'solved','answer':answer,'answer_language':language,'result':value,'learned_logic':dict(result,model='ternary-operators-v1',semantics='strong_Kleene')}
