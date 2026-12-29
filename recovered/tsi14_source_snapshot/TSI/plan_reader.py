"""Complete bounded plan grammars. The trained head chooses an operation; this binds its operands."""
import re,unicodedata
def fold(s):return ''.join(c for c in unicodedata.normalize('NFKD',s.casefold().replace('ł','l')) if not unicodedata.combining(c))
N=r'(-?\d+(?:[.,]\d+)?)'
RULES=[
 (rf'(?:dodaj|dolicz) {N} do {N}','add'),(rf'(?:odejmij|odlicz) {N} od {N}','subtract_from'),
 (rf'od {N} (?:odejmij|odlicz) {N}','subtract_reversed'),
 (rf'(?:pomnoz|przemnoz) {N} przez {N}','multiply'),(rf'(?:podziel|rozdziel) {N} przez {N}','divide'),
 (rf'(?:pomnoz|przemnoz) {N} przez {N},? (?:potem|nastepnie) dodaj {N}','multiply_add'),
 (rf'(?:pomnoz|przemnoz) {N} przez {N},? (?:potem|nastepnie) odejmij {N}','multiply_subtract'),
 (rf'dodaj {N} do {N},? (?:potem|nastepnie) pomnoz (?:wynik )?przez {N}','add_multiply'),
 (rf'odejmij {N} od {N},? (?:potem|nastepnie) podziel (?:wynik )?przez {N}','subtract_divide'),
 (rf'kupiono {N} (?:rzeczy|sztuk) po {N} zl,? zaplacono {N} zl[. ]+ile reszty','change'),
 (rf'add {N} to {N}','add'),(rf'subtract {N} from {N}','subtract_from'),(rf'multiply {N} by {N}','multiply'),(rf'divide {N} by {N}','divide'),
 (rf'multiply {N} by {N},? then subtract {N}(?: from the result)?','multiply_subtract'),
 (rf'add {N} to {N},? then multiply (?:the result )?by {N}','add_multiply'),
 (rf'subtract {N} from {N},? then divide (?:the result )?by {N}','subtract_divide'),
 (rf'multiply {N} by {N},? then add {N}(?: to the result)?','multiply_add'),
 (rf'(?:i bought|you bought|someone bought) {N} items (?:at|for) {N} each (?:and paid|with payment of) {N}[.] (?:how much change|what is the change)','change')]
def parse(text):
 if not isinstance(text,str) or len(text)>400:return None
 from number_words import normalize
 raw=fold(text).strip().rstrip('.?!').strip()
 raw=re.sub(r'^(?:prosze|please)[, ]+','',raw)
 raw=re.sub(r'^(?:czy mozesz|mozesz|can you|could you)\s+','',raw)
 raw=re.sub(r'^(?:policzyc|obliczyc|policz|oblicz|calculate|compute)\s+','',raw)
 raw=re.sub(r'^(?:ile to jest|ile jest|ile wynosi|what is|how much is)\s+','',raw)
 infix=re.fullmatch(r'(.+?)\s+(plus|minus|razy|times|pomnozone przez|podzielone przez|divided by)\s+(.+)',raw)
 if infix:
  left,right=[normalize(v).strip() for v in (infix[1],infix[3])]
  if re.fullmatch(N,left) and re.fullmatch(N,right):
   values=[left.replace(',','.'),right.replace(',','.')]
   if all(abs(float(v))<=1000000 for v in values):
    op={'plus':'add','minus':'subtract_from','razy':'multiply','times':'multiply','pomnozone przez':'multiply','podzielone przez':'divide','divided by':'divide'}[infix[2]]
    if infix[2]=='minus':values.reverse()
    return {'operator':op,'values':values}
 t=normalize(raw).strip().rstrip('.?!').strip()
 t=re.sub(r'^(?:prosze|please|could you|can you|first)\s+','',t)
 for pattern,op in RULES:
  m=re.fullmatch(pattern,t)
  if m:
   values=[v.replace(',','.') for v in m.groups()]
   if any(abs(float(v))>1000000 for v in values):return None
   if op=='change' and any(float(v)<0 for v in values):return None
   if op=='subtract_reversed':op='subtract_from';values.reverse()
   return {'operator':op,'values':values}
 return None
def expression(plan):
 a,b,*rest=plan['values'];a='('+a+')';b='('+b+')';c='('+rest[0]+')' if rest else ''
 return {'add':f'{a}+{b}','subtract_from':f'{b}-{a}','multiply':f'{a}*{b}','divide':f'{a}/{b}', 'multiply_add':f'({a}*{b})+{c}','multiply_subtract':f'({a}*{b})-{c}','add_multiply':f'({a}+{b})*{c}','subtract_divide':f'({b}-{a})/{c}','change':f'{c}-({a}*{b})'}[plan['operator']]
