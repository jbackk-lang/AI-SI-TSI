"""Conservative quality checks for Wikipedia training extracts."""
import re
ABBR={'łac','gr','ang','niem','fr','pol','np','tj','tzn','itd','itp','m.in','dr','prof','św','ur','zm','ok','r'}
def first_sentence(text):
 text=re.sub(r'\s+',' ',text).strip();depth=0
 for i,ch in enumerate(text):
  if ch=='(':depth+=1
  elif ch==')':depth=max(0,depth-1)
  if ch in '.!?' and depth==0 and (i+1==len(text) or text[i+1].isspace()):
   token=re.search(r'([\w.]+)$',text[:i],re.UNICODE)
   if ch=='.' and token and (token.group(1).casefold() in ABBR or len(token.group(1))==1):continue
   return text[:i+1]
 return text

def validate_answer(text):
 text=text.strip()
 if len(re.findall(r'[^\W\d_]+',text))<7:return 'too_short'
 if not text.endswith(('.', '!', '?')):return 'unfinished_sentence'
 if text.count('(')!=text.count(')'):return 'unbalanced_parentheses'
 if re.search(r'(?:może oznaczać|mogą oznaczać|ujednoznacznienie|miejscowości w Polsce)',text,re.I):return 'ambiguous_list'
 if re.search(r'(?:rozróżniane|następujące|poniżej|dwa znaczenia).*:\s*$',text,re.I):return 'list_introduction'
 return None

def definition(source):
 if 'disambiguation' in source.get('pageprops',{}):raise ValueError('disambiguation_page')
 text=first_sentence(source['text']);reason=validate_answer(text)
 if reason:raise ValueError(reason)
 return text

def audit_rows(rows):
 good=[];bad=[]
 for row in rows:
  reason=validate_answer(row.get('answer',''))
  if reason:bad.append({'row':row,'reason':reason})
  else:good.append(row)
 return good,bad
