"""Read concept questions from the same local reference used by the glossary UI."""
from html.parser import HTMLParser
from functools import lru_cache
from pathlib import Path
import json,re,unicodedata

def normalize(text):return ''.join(c for c in unicodedata.normalize('NFKD',text.lower().replace('ł','l')) if not unicodedata.combining(c)).strip()
class DataScript(HTMLParser):
 def __init__(self):super().__init__();self.active=False;self.parts=[]
 def handle_starttag(self,tag,attrs):
  if tag=='script' and dict(attrs).get('id')=='math-glossary-data':self.active=True
 def handle_endtag(self,tag):
  if tag=='script':self.active=False
 def handle_data(self,data):
  if self.active:self.parts.append(data)

@lru_cache(maxsize=4)
def index(root):
 parser=DataScript();parser.feed((Path(root)/'dashboard/glossary.html').read_text(encoding='utf-8'));rows=json.loads(''.join(parser.parts));result={}
 for row in rows:
  names=[row.get('pl',''),row.get('en','')]
  # The UI's synonym fields also contain broad search keywords; these are
  # deliberately not treated as equivalent definitions.
  for name in names:
   if isinstance(name,str) and name.strip():result.setdefault(normalize(name),[]).append(row)
 return result

def lookup(root,text,language='pl',context=None):
 value=normalize(text).rstrip('?.! ')
 match=re.fullmatch(r'(?:co to(?: jest)?|czym jest|co oznacza|wyjasnij(?: pojecie)?|what is|define|explain)\s+(.+)',value)
 if not match:return None
 term=re.sub(r'\s+(?:w (?:tym |biezacym )?zadaniu|na (?:tym )?rysunku|in (?:this|the) (?:task|exercise|problem))$','',match[1]).strip('„”" ')
 try:rows=index(str(Path(root).resolve())).get(term,[])
 except (OSError,ValueError):return None
 unique={str(row['id']):row for row in rows};rows=list(unique.values())
 if not rows:return None
 en=language=='en'
 if len(rows)>1:return {'status':'needs_clarification','answer':('Które znaczenie chcesz omówić? ' if not en else 'Which meaning do you want to discuss? ')+', '.join(row.get('en' if en else 'pl') or row.get('pl') or row.get('en') for row in rows[:6])}
 row=rows[0];name=row.get('en' if en else 'pl') or row.get('pl') or row.get('en');definition=row.get('definition_en' if en else 'definition_pl')
 if not definition:return {'status':'needs_clarification','answer':('Definicja w wybranym języku wymaga uzupełnienia. Otwórz hasło w słowniku.' if not en else 'The definition in this language needs expansion. Open the glossary entry.'),'dictionary_link':'/slownik#term='+str(row['id'])}
 paragraphs=[name+' — '+definition]
 details=row.get('detail_en' if en else 'detail_pl')
 if isinstance(details,str):
  for paragraph in re.split(r'\n\s*\n',details):
   if paragraph.strip() and paragraph.strip()!=definition.strip() and sum(len(v) for v in paragraphs)+len(paragraph)<=2200:paragraphs.append(paragraph.strip())
   if len(paragraphs)>=3:break
 focus=context.get('focus') if isinstance(context,dict) else None
 if isinstance(focus,dict) and focus.get('label'):paragraphs.append(('Wskazany element w zadaniu: ' if not en else 'Selected item in the exercise: ')+str(focus['label'])+(' = '+str(focus['value']) if focus.get('value') else ''))
 return {'status':'definition','answer':'\n\n'.join(paragraphs),'answer_method':'local_mathematical_reference','dictionary_link':'/slownik#term='+str(row['id']),'definition_language':language}
