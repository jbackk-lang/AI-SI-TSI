"""Audited experimental text -> explicit geometry slots -> existing solver -> learned wording.
Closed compositional grammar; entire clauses must match. Not an unconstrained language reader.
"""
from pathlib import Path
import re,json,argparse
import sympy as s
from physical_units import plain,parse_unit
from geometry_measurements import solve_named,number,FIELDS
from slot_copy_language import load,decode
ROOT=Path(__file__).parent
SHAPES={'square':r'kwadrat(?:u)?','rectangle':r'prostokat(?:a|u)?','circle':r'kol(?:o|a)','triangle':r'trojkat(?:a|u)?'}
ROLES={'a':['dlugosc','bok','podstawa','podstawe'],'b':['szerokosc'],'h':['wysokosc'],'r':['promien'],'d':['srednica','srednice'],'area':['pole','powierzchnia','powierzchnie'],'perimeter':['obwod']}
ROLE_PATTERN='|'.join(re.escape(w) for words in ROLES.values() for w in words)
SHAPE_PATTERN='|'.join(SHAPES.values())
VALUE=r'-?\d{1,8}(?:[.,]\d{1,6})?(?:/\d{1,8})?'
UNIT=r'[a-z]+(?:\^?[23])?'
WORDS={'area':('pole','pola'),'perimeter':('obwód','obwodu'),'a':('długość','długości'),'b':('szerokość','szerokości'),'h':('wysokość','wysokości'),'r':('promień','promienia'),'d':('średnica','średnicy')}

def unit_symbol(word):return re.sub(r'([a-z]+)\^?([23])$',lambda m:m[1]+{'2':'²','3':'³'}[m[2]],word)

def role(word):return next(k for k,v in ROLES.items() if word in v)

def parse(text):
 if not isinstance(text,str) or not 1<=len(text.strip())<=1500:return dict(status='needs_clarification',issues=[dict(message='Podaj opis o długości 1–1500 znaków.')])
 t=plain(text);shapes=[k for k,p in SHAPES.items() if re.search(r'\b(?:'+p+r')\b',t)]
 frame=dict(shape=shapes[0] if len(shapes)==1 else None,givens={},targets=[],output_units={},evidence=[],issues=[],reader='closed_clause_slot_grammar')
 def issue(message,clause=None):frame['issues'].append(dict(message=message,clause=clause))
 if len(shapes)!=1:issue('Wskaż jedną obsługiwaną figurę: kwadrat, prostokąt, koło lub trójkąt.');return dict(status='needs_clarification',frame=frame,issues=frame['issues'])
 # Every nonempty clause is handled once; decimals are not sentence boundaries.
 segments=re.split(r'(?<!\d)\.|\.(?!\d)|[?;!]|\s+(?:i|oraz|a)\s+',t)
 for raw in segments:
  clause=raw.strip(' ,:\n\t')
  if not clause:continue
  original=clause
  if re.fullmatch(r'(?:dany jest\s+)?(?:'+SHAPES[frame['shape']]+r')',clause):frame['evidence'].append(dict(clause=original,kind='shape'));continue
  clause=re.sub(r'^(?:'+SHAPES[frame['shape']]+r')\s+ma\s+','',clause)
  fact=re.fullmatch(r'(?P<role>'+ROLE_PATTERN+r')(?:\s+(?:'+SHAPE_PATTERN+r'))?\s+(?:(?:wynosi|to|ma|jest rowna|jest rowny|jest rowne)\s+)?(?P<value>'+VALUE+r')\s*(?P<unit>'+UNIT+r')',clause)
  if fact:
   key=role(fact['role']);item=dict(value=fact['value'].replace(',','.'),unit=unit_symbol(fact['unit']))
   try:
    parsed=parse_unit(item['unit']);value=number(item['value'])*parsed.factor
    if key in frame['givens']:
     old=frame['givens'][key];oldunit=parse_unit(old['unit'])
     if oldunit.dimensions!=parsed.dimensions or s.simplify(number(old['value'])*oldunit.factor-value)!=0:issue('Sprzeczne wartości wielkości: '+WORDS[key][0]+'.',original);continue
   except ValueError as error:issue(str(error),original);continue
   frame['givens'][key]=item;frame['evidence'].append(dict(clause=original,kind='given',field=key,item=item));continue
  goal=re.fullmatch(r'(?:oblicz|wyznacz|podaj|ile wynosi|jakie jest|jaki jest)\s+(?P<role>'+ROLE_PATTERN+r')(?:\s+(?:'+SHAPE_PATTERN+r'))?(?:\s+w\s+(?P<unit>'+UNIT+r'))?',clause)
  if goal:
   key=role(goal['role'])
   if key in frame['targets']:issue('Powtórzony cel obliczenia.',original);continue
   frame['targets'].append(key)
   if goal['unit']:frame['output_units'][key]=unit_symbol(goal['unit'])
   frame['evidence'].append(dict(clause=original,kind='goal',field=key));continue
  issue('Nie potwierdzono znaczenia całego fragmentu; nie pomijam go.',original)
 if not frame['targets']:issue('Wskaż szukaną wielkość, np. „Oblicz pole w cm²”.')
 if len(frame['targets'])>2:issue('Obsługiwane są najwyżej dwa cele.')
 return dict(status='needs_clarification' if frame['issues'] else 'analyzed',frame=frame,issues=frame['issues'])

class LanguageSolverBridge:
 def __init__(self,checkpoint=None):self.checkpoint=Path(checkpoint) if checkpoint else None;self._model=None
 def answer(self,key,exact,unit,style=0,shape=None):
  if self._model is None:
   if self.checkpoint:self._model=load(self.checkpoint)
   else:
    from active_language_writer import load_active
    self._model=load_active()
  model,vocab=self._model
  # Generic learned noun/value/unit grammar; lexical roles and exact symbolic value are explicit slots.
  skeleton=decode(model,[[7,0,style]],vocab)[0];nom,gen=({"square":("bok","boku"),"triangle":("podstawa","podstawy")}.get(shape,WORDS[key]) if key=="a" else WORDS[key])
  text=skeleton.replace('<noun>',nom).replace('<genitive>',gen).replace('<value>',exact).replace('<unit>',unit)
  normalized=' '.join(text.split())
  patterns=[rf'{re.escape(nom)} wynosi (?P<value>.+) {re.escape(unit)} \.',rf'wartość {re.escape(gen)} to (?P<value>.+) {re.escape(unit)} \.']
  matches=[m for pattern in patterns if (m:=re.fullmatch(pattern,normalized))]
  verified=len(matches)==1 and matches[0]['value']==exact
  return dict(status='verified' if verified else 'generation_rejected',text=re.sub(r'\s+([.?!])',r'\1',text).capitalize() if verified else None,meaning=dict(target=key,exact=exact,unit=unit),method='trained_grammar_exact_symbolic_slot_copy',meaning_preserved=verified)
 def run(self,text,style=0):
  read=parse(text)
  result=dict(schema='tsi.language_solver_bridge/1',master_matrix=1,input=text,reading=read,experimental=True)
  if read['status']!='analyzed':return result|dict(status='needs_clarification',issues=read['issues'])
  frame=read['frame']
  try:solved=solve_named({k:frame[k] for k in ['shape','givens','targets','output_units']})
  except ValueError as error:return result|dict(status='needs_clarification',issues=[dict(message=str(error))])
  result['solver']=solved
  if solved['status']!='solved':
   issues=solved.get('issues') or [dict(message=solved.get('reason','Nie ma jednoznacznego rozwiązania.'))]
   missing=[dict(m,label=('szerokość prostokąta' if m['field']=='b' and frame['shape']=='rectangle' else m['label'])) for issue in issues for m in issue.get('missing',[])]
   return result|dict(status='needs_clarification',issues=issues,missing=missing,message='Brakuje: '+', '.join(m['label'] for m in missing)+'.' if missing else issues[0]['message'])
  answers=[]
  try:
   for row in solved['results']:
    value=row['solutions'][0]
    if len(row['solutions'])!=1 or not value['verified']:return result|dict(status='needs_clarification',issues=[dict(message='Solver nie potwierdził jednoznacznego wyniku.')])
    answers.append(self.answer(row['target'],value['exact'],value['unit'],style,frame['shape']))
  except (OSError,RuntimeError,KeyError,ValueError) as error:return result|dict(status='model_unavailable',issues=[dict(message='Nie można wczytać modelu formułowania odpowiedzi.',error_type=type(error).__name__)])
  verified=bool(answers) and all(a['meaning_preserved'] for a in answers)
  return result|dict(status='solved' if verified else 'generation_rejected',answers=answers,verified=verified,verification=dict(full_clause_coverage=True,solver_substitution=solved['verified'],answer_meaning_preserved=verified),scope='Controlled grammar, four shapes, exact existing solver and learned answer wording. Not general language understanding or learned arithmetic.')

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('text');a=p.parse_args();print(json.dumps(LanguageSolverBridge().run(a.text),ensure_ascii=False,indent=2))
