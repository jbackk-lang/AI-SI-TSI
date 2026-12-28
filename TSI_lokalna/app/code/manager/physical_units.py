"""Bounded unit grammar: exact SI dimensions, aliases and explicit ambiguity."""
import ast
import difflib
import re
import unicodedata
from dataclasses import dataclass
import sympy as s

ZERO=(0,)*7
@dataclass(frozen=True)
class Unit:
    factor: object
    dimensions: tuple
    symbol: str
    offset: object=s.S.Zero
    meaning: str=''

def dim(*values):return tuple(values)+(0,)*(7-len(values))
REGISTRY={};ALIASES={}
def plain(text):return ''.join(c for c in unicodedata.normalize('NFKD',text.lower().replace('ł','l')) if not unicodedata.combining(c))
def add(symbol,factor,dimensions,names=(),offset=0,meaning=''):
    REGISTRY[symbol]=Unit(s.sympify(factor),dimensions,symbol,s.sympify(offset),meaning)
    for name in names:ALIASES[plain(name)]=symbol

add('m',1,dim(1),['metr','metry','metrow','metre','meter'])
add('kg',1,dim(0,1),['kilogram','kilogramy'])
add('g',s.Rational(1,1000),dim(0,1),['gram','gramy'])
add('s',1,dim(0,0,1),['sekunda','sekundy','sekund','second'])
add('A',1,dim(0,0,0,1),['amper','ampere'])
add('K',1,dim(0,0,0,0,1),['kelwin','kelvin'])
add('mol',1,dim(0,0,0,0,0,1),['mol'])
add('cd',1,dim(0,0,0,0,0,0,1),['kandela','candela'])
DERIVED={
 'rad':(ZERO,['radian']), 'sr':(ZERO,['steradian']),
 'Hz':(dim(0,0,-1),['herc','hertz']), 'N':(dim(1,1,-2),['niuton','newton']),
 'Pa':(dim(-1,1,-2),['paskal','pascal']), 'J':(dim(2,1,-2),['dzul','joule']),
 'W':(dim(2,1,-3),['wat','watt']), 'C':(dim(0,0,1,1),['kulomb','coulomb']),
 'V':(dim(2,1,-3,-1),['wolt','volt']), 'F':(dim(-2,-1,4,2),['farad']),
 'Ω':(dim(2,1,-3,-2),['om','ohm']), 'S':(dim(-2,-1,3,2),['simens','siemens']),
 'Wb':(dim(2,1,-2,-1),['weber']), 'T':(dim(0,1,-2,-1),['tesla']),
 'H':(dim(2,1,-2,-2),['henr','henry']), 'lm':(dim(0,0,0,0,0,0,1),['lumen']),
 'lx':(dim(-2,0,0,0,0,0,1),['luks','lux']), 'Bq':(dim(0,0,-1),['bekerel','becquerel']),
 'Gy':(dim(2,0,-2),['grej','gray']), 'Sv':(dim(2,0,-2),['siwert','sievert']),
 'kat':(dim(0,0,-1,0,0,1),['katal'])}
for symbol,(dimensions,names) in DERIVED.items():add(symbol,1,dimensions,names,meaning={'rad':'angle','sr':'solid_angle'}.get(symbol,''))
add('l',s.Rational(1,1000),dim(3),['litr','litry','litrow','liter','litre'])
add('L',s.Rational(1,1000),dim(3))
add('Wh',3600,dim(2,1,-2),['watogodzina','watt-hour'])
PREFIXES=[('Q',30,'quetta'),('R',27,'ronna'),('Y',24,'jotta'),('Z',21,'zetta'),('E',18,'eksa'),('P',15,'peta'),('T',12,'tera'),('G',9,'giga'),('M',6,'mega'),('k',3,'kilo'),('h',2,'hekto'),('da',1,'deka'),('d',-1,'decy'),('c',-2,'centy'),('m',-3,'mili'),('µ',-6,'mikro'),('n',-9,'nano'),('p',-12,'piko'),('f',-15,'femto'),('a',-18,'atto'),('z',-21,'zepto'),('y',-24,'jokto'),('r',-27,'ronto'),('q',-30,'quecto')]
for base in list(REGISTRY):
    if base=='kg':continue
    names=[name for name,symbol in ALIASES.items() if symbol==base]
    for prefix,power,name in PREFIXES:
        unit=REGISTRY[base];symbol=prefix+base
        if symbol not in REGISTRY:add(symbol,unit.factor*10**s.Integer(power),unit.dimensions,[name+n for n in names],meaning=unit.meaning)
        if prefix=='µ':
            REGISTRY['u'+base]=Unit(REGISTRY[symbol].factor,unit.dimensions,'u'+base,meaning=unit.meaning)
            REGISTRY['μ'+base]=Unit(REGISTRY[symbol].factor,unit.dimensions,'μ'+base,meaning=unit.meaning)
for symbol,factor,d,names in [('min',60,dim(0,0,1),['minuta','minuty']),('h',3600,dim(0,0,1),['godzina','godziny','hour']),('d',86400,dim(0,0,1),['doba','dzien','day']),('t',1000,dim(0,1),['tona','tony']),('ha',10000,dim(2),['hektar']),('bar',100000,dim(-1,1,-2),['bar']),('atm',101325,dim(-1,1,-2),['atmosfera']),('in',s.Rational(127,5000),dim(1),['cal','inch']),('ft',s.Rational(381,1250),dim(1),['stopa','foot']),('mi',s.Rational(201168,125),dim(1),['mila','mile'])]:add(symbol,factor,d,names)
add('°C',1,dim(0,0,0,0,1),['celsjusz','stopien celsjusza','celsius'],s.Rational(27315,100))
add('°F',s.Rational(5,9),dim(0,0,0,0,1),['fahrenheit'],s.Rational(45967,180))
add('1',1,ZERO,['ulamek','ratio'])
add('%',s.Rational(1,100),ZERO,['procent','percent'])
add('ppm',s.Rational(1,10**6),ZERO,['czesci na milion'])
add('ppb',s.Rational(1,10**9),ZERO,['czesci na miliard'])
add('M',1000,dim(-3,0,0,0,0,1),['molar','molarny'])
for prefix,power,name in PREFIXES:add(prefix+'M',1000*10**s.Integer(power),dim(-3,0,0,0,0,1),[name+'molarny'])
add('uM',s.Rational(1,1000),dim(-3,0,0,0,0,1))
add('μM',s.Rational(1,1000),dim(-3,0,0,0,0,1))
for name,symbol in [('metr kwadratowy','m^2'),('metry kwadratowe','m^2'),('metr szescienny','m^3'),('kilometr na godzine','km/h'),('kilometry na godzine','km/h'),('metr na sekunde','m/s')]:ALIASES[plain(name)]=symbol

class UnitError(ValueError):
    def __init__(self,text,reason,suggestions=()):
        self.text=text;self.reason=reason;self.suggestions=list(suggestions)
        super().__init__(f'Jednostka „{text}”: {reason}'+(f'. Podpowiedzi: {", ".join(suggestions)}' if suggestions else ''))

def parse_unit(text):
    original=str(text).strip()
    if not original or len(original)>100:raise UnitError(original,'wpisz nazwę lub skrót jednostki')
    text=ALIASES.get(plain(original),original)
    if text in REGISTRY:return REGISTRY[text]
    text=text.replace('−','-').replace('·','*').replace('×','*').replace(' per ','/').replace(' na ','/').replace('**','^')
    text=re.sub(r'[⁻⁺⁰¹²³⁴⁵⁶⁷⁸⁹]+',lambda m:'^'+m[0].translate(str.maketrans('⁻⁺⁰¹²³⁴⁵⁶⁷⁸⁹','-+0123456789')),text)
    text=re.sub(r'([a-zA-ZµμΩ]+)([23])\b',r'\1^\2',text)
    text=re.sub(r'([a-zA-ZµμΩ]+)([+-]\d+)\b',r'\1^\2',text)
    text=re.sub(r'(?<=[\w)])\s+(?=[\w(])','*',text).replace('^','**')
    names={}
    def token(m):
        name=m[0];symbol=ALIASES.get(plain(name),name) if name not in REGISTRY else name
        if symbol not in REGISTRY:raise UnitError(original,f'nie rozpoznano fragmentu „{name}”',difflib.get_close_matches(name,list(REGISTRY)+list(ALIASES),n=4,cutoff=.5))
        key='u'+str(len(names));names[key]=REGISTRY[symbol];return key
    try:
        expression=re.sub(r'[^\W\d_]+',token,text,flags=re.UNICODE)
        tree=ast.parse(expression,mode='eval')
        if len(list(ast.walk(tree)))>70:raise ValueError()
        def visit(node):
            if isinstance(node,ast.Name) and node.id in names:return names[node.id]
            if isinstance(node,ast.Constant) and node.value==1:return REGISTRY['1']
            if isinstance(node,ast.BinOp) and isinstance(node.op,(ast.Mult,ast.Div)):
                a,b=visit(node.left),visit(node.right)
                if a.offset or b.offset:raise UnitError(original,'temperaturę °C/°F przeliczaj osobno; w iloczynach użyj K')
                sign=-1 if isinstance(node.op,ast.Div) else 1
                dimensions=tuple(x+sign*y for x,y in zip(a.dimensions,b.dimensions))
                meaning=''
                if dimensions==ZERO and a.dimensions!=ZERO:
                    basis=a.dimensions
                    if next(v for v in basis if v)!=abs(next(v for v in basis if v)):basis=tuple(-v for v in basis)
                    meaning='ratio:'+{dim(0,1):'mass',dim(3):'volume',dim(0,0,0,0,0,1):'amount'}.get(basis,str(basis))
                return Unit(a.factor*b.factor**sign,dimensions,original,meaning=meaning)
            if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Pow):
                exponent=node.right
                sign=1
                if isinstance(exponent,ast.UnaryOp) and isinstance(exponent.op,(ast.USub,ast.UAdd)):
                    sign=-1 if isinstance(exponent.op,ast.USub) else 1;exponent=exponent.operand
                if not isinstance(exponent,ast.Constant) or type(exponent.value) is not int or abs(exponent.value)>12:raise ValueError()
                a=visit(node.left);power=sign*exponent.value
                if a.offset:raise ValueError()
                return Unit(a.factor**power,tuple(x*power for x in a.dimensions),original,meaning=a.meaning if power==1 else '')
            raise ValueError()
        return visit(tree.body)
    except UnitError:raise
    except (SyntaxError,ValueError,TypeError,ZeroDivisionError):raise UnitError(original,'nieprawidłowy zapis; użyj np. kg/m³ lub N*m') from None

KINDS={'length':dim(1),'area':dim(2),'volume':dim(3),'time':dim(0,0,1),'speed':dim(1,0,-1),'mass':dim(0,1),'density':dim(-3,1),'flow':dim(3,0,-1)}
KINDS.update({'amount':dim(0,0,0,0,0,1),'concentration':dim(-3,0,0,0,0,1),'molar_mass':dim(0,1,0,0,0,-1),'molality':dim(0,-1,0,0,0,1)})
def typed_factor(text,kind,legacy):
    if kind not in KINDS:
        if text not in legacy[kind]:raise UnitError(str(text),'jednostka nie pasuje do tego pola',list(legacy[kind]))
        return legacy[kind][text]
    unit=parse_unit(text)
    if unit.dimensions!=KINDS[kind]:raise UnitError(str(text),'niezgodny wymiar fizyczny')
    return unit.factor

def convert(request):
    from relations import number
    issues=[];units={}
    for field in ('from_unit','to_unit'):
        try:units[field]=parse_unit(request.get(field,''))
        except UnitError as error:issues.append({'field':field,'input':error.text,'message':str(error),'suggestions':error.suggestions})
    try:value=number(request.get('value',''))
    except (ValueError,TypeError,ZeroDivisionError) as error:issues.append({'field':'value','input':str(request.get('value','')),'message':str(error)})
    base={'task':'relations','model':'conversion','learned_inference':False,'issues':issues}
    if issues:return base|{'status':'invalid_input','solutions':[]}
    a,b=units['from_unit'],units['to_unit']
    if a.dimensions!=b.dimensions:return base|{'status':'invalid_input','solutions':[],'issues':[{'field':'to_unit','input':request['to_unit'],'message':f'Jednostka „{request["to_unit"]}” ma inny wymiar niż „{request["from_unit"]}”. Wybierz jednostkę tej samej wielkości.'}]}
    if a.dimensions==ZERO and a.meaning!=b.meaning:
        meanings=(a.meaning,b.meaning)
        expected=next((meaning[6:] for meaning in meanings if meaning.startswith('ratio:')),'')
        if any(meaning in ('angle','solid_angle') for meaning in meanings) or all(meaning.startswith('ratio:') for meaning in meanings):
            return base|{'status':'invalid_input','solutions':[],'issues':[{'field':'to_unit','input':request['to_unit'],'message':f'„{request["from_unit"]}” i „{request["to_unit"]}” opisują różne rodzaje wielkości bezwymiarowych. Sama zgodność wymiarów nie wystarcza.'}]}
        if expected and not a.meaning.startswith('ratio:') and request.get('relative_basis')!=expected:
            return base|{'status':'invalid_input','solutions':[],'issues':[{'field':'relative_basis','input':request['from_unit']+' → '+request['to_unit'],'message':'Doprecyzuj rodzaj udziału: masowy, objętościowy czy molowy. Wybierz rodzaj zgodny z jednostką ilorazu; ppm i % same go nie określają.'}]}
    canonical=value*a.factor+a.offset
    if a.dimensions==dim(0,0,0,0,1) and canonical<0:return base|{'status':'invalid_input','solutions':[],'issues':[{'field':'value','input':str(value),'message':'Temperatura jest poniżej zera bezwzględnego.'}]}
    result=s.simplify((canonical-b.offset)/b.factor)
    return base|{'status':'solved','verified':True,'solutions':[{'exact':str(result),'approx':str(s.N(result,12)),'unit':request['to_unit']}],'equations':[f'({value} × {a.factor} + {a.offset} − {b.offset}) / {b.factor}'],'conversions':[]}
