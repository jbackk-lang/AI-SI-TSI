"""Selected writing checks with positions, uncertainty and no automatic rewrite."""
import re
class WritingRules:
 def __init__(self,morphology):self.morphology=morphology
 def inspect(self,text):
  issues=[];stack=[];quote=None;pairs={')':'(',']':'[','}':'{'};quote_pairs={'„':'”','«':'»','"':'"'}
  def issue(kind,pos,message,severity='error',suggestion=None):
   row=dict(kind=kind,start=pos,end=pos+1,line=text.count('\n',0,pos)+1,column=pos-(text.rfind('\n',0,pos)+1)+1,message=message,severity=severity)
   if suggestion:row['suggestion']=suggestion
   issues.append(row)
  for i,char in enumerate(text):
   if quote:
    if char==quote[0]:quote=None
    continue
   if char in quote_pairs:quote=(quote_pairs[char],i);continue
   if char in '([{':stack.append((char,i))
   elif char in pairs:
    if not stack:issue('unmatched_closing',i,'Brakuje znaku otwierającego przed „'+char+'”.')
    elif stack[-1][0]!=pairs[char]:issue('mismatched_bracket',i,'Zamknięcie „'+char+'” nie pasuje do „'+stack[-1][0]+'”.')
    else:stack.pop()
  for char,i in stack:issue('unclosed_bracket',i,'Brakuje zamknięcia dla „'+char+'”.')
  if quote:issue('unclosed_quote',quote[1],'Brakuje zamykającego cudzysłowu „'+quote[0]+'”.')
  for m in re.finditer(r'[^\W\d_]\s+([,.;!?])',text,re.UNICODE):issue('space_before_punctuation',m.start(1),'Usuń odstęp przed znakiem interpunkcyjnym.','warning')
  for m in re.finditer(r',(?=[^\W\d_])',text,re.UNICODE):issue('missing_space',m.start(),'Po przecinku zwykle potrzebny jest odstęp.','warning')
  unknown=[]
  for m in re.finditer(r'[^\W\d_]+',text,re.UNICODE):
   word=m[0];analyses=self.morphology.lookup(word)
   if any(row.get('known') for row in analyses):continue
   unknown.append(dict(word=word,start=m.start(),end=m.end()))
   if word.casefold().startswith('nie') and len(word)>3:
    rest=word[3:]
    if any(row.get('kind') in ('fin','praet','impt') for row in self.morphology.lookup(rest)):
     issue('nie_with_verb',m.start(),'Sprawdź rozdzielny zapis „nie” z osobową formą czasownika.','warning','nie '+rest)
  return dict(schema='tsi.writing/1',state='issues' if issues else 'no_detected_issues',issues=issues,unknown_words=unknown,automatic_rewrite=False,reference='https://rjp.pan.pl/zasady-pisowni-i-interpunkcji-polskiej-2/',scope='Selected checks only; absence of findings is not a certificate of complete spelling or punctuation correctness.')
