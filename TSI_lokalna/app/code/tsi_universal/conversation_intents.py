"""Bounded conversational acts; unknown clauses are not silently discarded."""
import re,unicodedata
PL={
 'greeting':'Cześć! W czym mogę pomóc?',
 'capabilities':'Mogę pracować z podanym tekstem i dokumentami, skracać i porządkować treść, zapisywać notatki oraz wykonywać obsługiwane obliczenia. Co chcesz zrobić?',
 'clarify':'Doprecyzuj pytanie: co dokładnie chcesz wiedzieć?',
 'wat':'Czy pytasz o możliwości TSI, czy o znaczenie słowa „wat”?',
}
EN={
 'greeting':'Hello! How can I help?',
 'capabilities':'I can work with supplied text and documents, summarise and organise content, save notes and perform supported calculations. What would you like to do?',
 'clarify':'Could you clarify what you would like to know?',
 'wat':'Are you asking about what TSI can do, or about the meaning of “wat”?',
}
def acts(text):
 if not isinstance(text,str) or len(text)>300:return None
 t=''.join(c for c in unicodedata.normalize('NFKD',text.casefold().replace('ł','l')) if not unicodedata.combining(c))
 parts=[p.strip(' .') for p in re.split(r'[?!;,]+',t) if p.strip(' .')]
 out=[]
 for part in parts:
  greeting=re.fullmatch(r'(hej|czesc|witaj|hello|hi|hey)(?:\s+(wat|what|co))?',part)
  if greeting:
   out.append('greeting')
   if greeting[2]:out.append('wat' if greeting[2]=='wat' else 'clarify')
  elif part in ('co masz','co potrafisz','co umiesz','jak mozesz pomoc','what can you do','what do you have','how can you help'):out.append('capabilities')
  elif part in ('wat','what','co'):out.append('wat' if part=='wat' else 'clarify')
  else:return None
 # Preserve established single-command behaviour and its current tests.
 if len(out)==1 and t.strip(' .?!') in ('hej','czesc','witaj','hello','co umiesz','co potrafisz','jak mozesz pomoc'):return None
 return list(dict.fromkeys(out)) if out else None
