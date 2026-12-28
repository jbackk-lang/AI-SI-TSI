import re
from plan_reader import fold
def scientific(text):
 t=text.strip().rstrip('?!').strip()
 if t.endswith('.') and not re.search(r'\d\.$',t):t=t[:-1]
 t=t.replace('^','**').replace('²','**2').replace('³','**3').replace('π','pi').replace('×','*').replace('÷','/').replace('−','-')
 if re.fullmatch(r'(evaluate|diff|integrate|solve|simplify|plot|det|inverse|transpose|rank|trace|eigenvalues)\s+.+',t,re.S):return t
 f=fold(t)
 patterns=[(r'(?:pochodna|rozniczkuj)(?: z)?\s+(.+)','diff'),(r'(?:calka|calkuj)(?: z)?\s+(.+)','integrate'),(r'(?:rozwiaz)(?: rownanie)?\s+(.+)','solve'),(r'(?:uprosc)\s+(.+)','simplify'),(r'(?:narysuj|rysuj)(?: wykres)?\s+(.+)','plot')]
 for pattern,op in patterns:
  m=re.fullmatch(pattern,f)
  if m:return op+' '+m[1]
 m=re.fullmatch(r'pierwiastek(?: kwadratowy)? z (.+)',f)
 if m:return 'evaluate sqrt('+m[1]+')'
 names=set(re.findall(r'[a-zA-Z_]\w*',t))
 allowed=set('x pi e E sqrt sin cos tan asin acos atan sinh cosh tanh log log10 exp factorial binomial abs Abs floor ceil sin_deg cos_deg tan_deg'.split())
 if names and names<=allowed and names-{'x'}:return ('solve ' if '=' in t else 'evaluate ')+t.replace('Abs(','abs(').replace('E','e')
 return None
