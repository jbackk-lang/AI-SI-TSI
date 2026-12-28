"""Teacher-owned exercises, separate from neural training and user finances."""
from contextlib import closing
from pathlib import Path
from fractions import Fraction
import json,re,sqlite3,time,uuid

TOPICS={'equations','story','geometry','triangle','units','physics','integral','matrix','logic','audit'}
LEVELS={'basic','secondary','university'}
class TeacherTasks:
 def __init__(self,path):
  self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True)
  with closing(self.connect()) as db,db:
   db.executescript('CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY, topic TEXT, level TEXT, title TEXT, prompt TEXT, hints TEXT, expected TEXT, params TEXT, active INTEGER, revision INTEGER, updated REAL); CREATE TABLE IF NOT EXISTS changes(seq INTEGER PRIMARY KEY,task_id TEXT,before_json TEXT,after_json TEXT,created REAL);')
 def connect(self):
  db=sqlite3.connect(self.path,timeout=10);db.row_factory=sqlite3.Row;return db
 def list(self,topic=None,admin=False):
  if topic is not None and topic not in TOPICS:raise ValueError('Nieznany dział / Unknown topic.')
  with closing(self.connect()) as db:
   rows=db.execute('SELECT * FROM tasks WHERE (? IS NULL OR topic=?) AND (? OR active=1) ORDER BY topic,level,title',(topic,topic,admin)).fetchall()
  result=[]
  for row in rows:
   item=dict(row);item['hints']=json.loads(item['hints']);item['params']=json.loads(item['params']);item['active']=bool(item['active'])
   if not admin:item.pop('expected',None)
   result.append(item)
  return {'tasks':result,'topics':sorted(TOPICS),'levels':sorted(LEVELS),'admin':admin}
 def edit(self,data):
  action=data.get('action','save');identifier=data.get('id') or uuid.uuid4().hex
  if not isinstance(identifier,str) or not re.fullmatch(r'[a-f0-9]{32}',identifier):raise ValueError('Nieprawidłowy identyfikator.')
  with closing(self.connect()) as db,db:
   db.execute('BEGIN IMMEDIATE');old=db.execute('SELECT * FROM tasks WHERE id=?',(identifier,)).fetchone()
   if old and data.get('revision')!=old['revision']:raise ValueError('Zadanie zmieniono w innym oknie. Wczytaj je ponownie.')
   if action in ('archive','restore'):
    if not old:raise ValueError('Nie znaleziono zadania.')
    item=dict(old);item.update(active=int(action=='restore'),revision=old['revision']+1,updated=time.time())
   elif action=='save':
    if data.get('topic') not in TOPICS or data.get('level') not in LEVELS:raise ValueError('Wybierz dział i poziom.')
    for key,limit in [('title',120),('prompt',4000),('expected',180)]:
     if not isinstance(data.get(key,''),str) or len(data.get(key,''))>limit or key!='expected' and not data.get(key,'').strip():raise ValueError('Sprawdź treść: '+key)
    hints=data.get('hints',[]);params=data.get('params',{})
    if not isinstance(hints,list) or len(hints)>10 or any(not isinstance(v,str) or len(v)>500 for v in hints):raise ValueError('Podaj do 10 wskazówek, do 500 znaków każda.')
    if not isinstance(params,dict) or len(json.dumps(params))>8000:raise ValueError('Niepoprawne parametry.')
    teaching_meta={k:params[k] for k in ('materials','formula') if k in params}
    if 'formula' in teaching_meta and (not isinstance(teaching_meta['formula'],str) or len(teaching_meta['formula'])>512):raise ValueError('Wzór: do 512 znaków.')
    materials=teaching_meta.get('materials',[])
    if not isinstance(materials,list) or len(materials)>6 or any(not isinstance(m,dict) or not re.fullmatch(r'[a-f0-9]{32}',str(m.get('id',''))) for m in materials):raise ValueError('Nieprawidłowa lista materiałów.')
    calculation_params={k:v for k,v in params.items() if k not in teaching_meta}
    if calculation_params:
     if data['topic']!='triangle':raise ValueError('Parametry obliczania kątów przypisz do działu Trójkąty.')
     from triangle_course import run
     probe=run(dict(calculation_params,action='analyze'))
     if probe['status']=='needs_data':raise ValueError(probe['answer'])
    item=dict(id=identifier,topic=data['topic'],level=data['level'],title=data['title'].strip(),prompt=data['prompt'].strip(),hints=json.dumps(hints,ensure_ascii=False),expected=data.get('expected','').strip(),params=json.dumps(params,ensure_ascii=False),active=1,revision=(old['revision']+1 if old else 1),updated=time.time())
   else:raise ValueError('Nieznana czynność.')
   db.execute('INSERT OR REPLACE INTO tasks VALUES(?,?,?,?,?,?,?,?,?,?,?)',tuple(item[k] for k in ('id','topic','level','title','prompt','hints','expected','params','active','revision','updated')))
   db.execute('INSERT INTO changes(task_id,before_json,after_json,created) VALUES(?,?,?,?)',(identifier,json.dumps(dict(old)) if old else None,json.dumps(item),time.time()))
  return {'status':'saved','id':identifier,'revision':item['revision']}
 def check(self,data):
  with closing(self.connect()) as db:row=db.execute('SELECT * FROM tasks WHERE id=? AND active=1',(data.get('id'),)).fetchone()
  if not row:raise ValueError('Nie znaleziono aktywnego zadania.')
  answer=data.get('answer','')
  if not isinstance(answer,str) or not 1<=len(answer.strip())<=180:raise ValueError('Wpisz odpowiedź do 180 znaków.')
  params=json.loads(row['params'])
  params={k:v for k,v in params.items() if k not in ('materials','formula')}
  if params:
   from triangle_course import run
   return run(dict(params,action='check',student_answer=answer,language=data.get('language','pl')))
  expected=row['expected']
  if not expected:return {'status':'unresolved','answer':'To zadanie wymaga omówienia z nauczycielem; nie ma wpisanego wzorca odpowiedzi.'}
  try:
   for value in (expected,answer):
    if not re.fullmatch(r'[+-]?\d{1,12}(?:[.,]\d{1,12}|/\d{1,12})?',value.strip()):raise ValueError()
   correct=Fraction(expected.replace(',','.'))==Fraction(answer.strip().replace(',','.'))
  except (ValueError,ZeroDivisionError):
   if expected.casefold().strip()==answer.casefold().strip():correct=True
   else:return {'status':'unresolved','answer':'Zapis różni się od wzorca. Nauczyciel powinien sprawdzić równoważność odpowiedzi.'}
  return {'status':'checked','student':{'correct':correct},'answer':'Odpowiedź zgodna.' if correct else 'Sprawdź wskazówki i spróbuj ponownie.'}
