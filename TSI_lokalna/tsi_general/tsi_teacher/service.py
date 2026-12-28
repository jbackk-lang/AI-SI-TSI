import datetime,hashlib,json,re,sqlite3,threading,urllib.parse
from pathlib import Path
from contextlib import closing
from .keys import Keys
from .providers import PROVIDERS,http_json,build,parse,available_models,model_id,RemoteError
from .web_search import query_text,relevant,public_data,search as web_search
from .evidence_gate import EvidenceGate

def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def excerpt(text,limit=650):
 if len(text)<=limit:return text
 prefix=text[:limit];ends=list(re.finditer(r'[.!?](?=\s|$)',prefix))
 return prefix[:ends[-1].end()] if ends else prefix.rsplit(' ',1)[0].rstrip()+'…'
class TeacherService:
 def __init__(self,root,offline=None,transport=http_json,keys=None,search_transport=None,gate=None,page_reader=None):
  self.root=Path(root);self.folder=self.root/'runtime/teacher';self.folder.mkdir(parents=True,exist_ok=True);self.path=self.folder/'knowledge.sqlite';self.settings=self.folder/'settings.json';self.keys=keys or Keys(self.folder/'keys');self.transport=transport;self.offline=offline or self.local_hint;self.lock=threading.Lock()
  self.search_transport=search_transport or (public_data if transport is http_json else transport)
  self.gate=gate or EvidenceGate(self.root)
  from .source_page import read_result
  self.page_reader=page_reader or read_result
  with closing(sqlite3.connect(self.path)) as db,db:
   db.execute('CREATE TABLE IF NOT EXISTS lessons(id INTEGER PRIMARY KEY,created TEXT,question TEXT,provider TEXT,model TEXT,answer TEXT,sources TEXT,state TEXT,review TEXT)')
   if 'language' not in [r[1] for r in db.execute('PRAGMA table_info(lessons)')]:db.execute("ALTER TABLE lessons ADD COLUMN language TEXT NOT NULL DEFAULT 'pl'")
   db.execute('CREATE TABLE IF NOT EXISTS calls(created TEXT,provider TEXT)')
   db.execute('CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY,lesson INTEGER,state TEXT,note TEXT,created TEXT)')
 def stage(self,name):
  callback=getattr(self,"progress",None)
  if callback:callback(name)
 def config(self):
  if self.settings.exists():return json.loads(self.settings.read_text(encoding='utf-8'))
  return dict(provider='gemini',models={p:s['model'] for p,s in PROVIDERS.items()},online=True,teacher_enabled=True,daily_limit=20,max_tokens=1536)
 def status(self):
  cfg=self.config();cfg['providers']=[dict(id=p,label=s['label'],key_saved=self.keys.present(p)) for p,s in PROVIDERS.items()]
  cfg['configured']=cfg['provider'] in PROVIDERS and bool(cfg['models'].get(cfg['provider'])) and self.keys.present(cfg['provider']);return cfg
 def save(self,data):
  if set(data)-{'provider','model','key','online','teacher_enabled','daily_limit','max_tokens'}:raise ValueError('Unknown teacher setting')
  cfg=self.config();provider=data.get('provider',cfg['provider'])
  if provider not in (*PROVIDERS,'none'):raise ValueError('Unknown provider')
  if provider in PROVIDERS:
   model=data.get('model',cfg['models'].get(provider,''))
   if model:model_id(model)
   cfg['models'][provider]=model
   if data.get('key'):self.keys.save(provider,data['key'])
  cfg['provider']=provider
  for name in ('online','teacher_enabled'):
   if name in data:
    if type(data[name])!=bool:raise ValueError('Use explicit boolean setting')
    cfg[name]=data[name]
  for name,lo,hi in [('daily_limit',1,100),('max_tokens',256,8192)]:
   if name in data:
    if type(data[name])!=int or not lo<=data[name]<=hi:raise ValueError('Invalid teacher limit')
    cfg[name]=data[name]
  temp=self.settings.with_suffix('.tmp');temp.write_text(json.dumps(cfg,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(self.settings);return self.status()
 def reserve(self,provider,limit):
  with closing(sqlite3.connect(self.path)) as db,db:
   db.execute('BEGIN IMMEDIATE');day=now()[:10]
   count=db.execute('SELECT COUNT(*) FROM calls WHERE substr(created,1,10)=?',(day,)).fetchone()[0]
   if count>=limit:return False
   db.execute('INSERT INTO calls VALUES(?,?)',(now(),provider));return True
 def record(self,question,provider,model,answer,sources,language='pl'):
  with closing(sqlite3.connect(self.path)) as db,db:
   cursor=db.execute('INSERT INTO lessons(created,question,provider,model,answer,sources,state,review,language) VALUES(?,?,?,?,?,?,?,?,?)',(now(),question,provider,model,answer,json.dumps(sources,ensure_ascii=False),'pending_review','',language));return cursor.lastrowid
 def lessons(self):
  with closing(sqlite3.connect(self.path)) as db:rows=db.execute('SELECT id,question,provider,model,answer,sources,state,review FROM lessons ORDER BY id DESC LIMIT 100').fetchall()
  return [dict(id=i,question=q,provider=p,model=m,answer=a,sources=json.loads(s),state=t,review=r) for i,q,p,m,a,s,t,r in rows]
 def review(self,identifier,state,note):
  if state not in ('approved_by_user','rejected') or not isinstance(note,str) or (state=='approved_by_user' and not note.strip()):raise ValueError('Record approval requires a verification note')
  with closing(sqlite3.connect(self.path)) as db,db:
   cursor=db.execute('UPDATE lessons SET state=?,review=? WHERE id=?',(state,note[:2000],identifier))
   if not cursor.rowcount:raise ValueError('Unknown lesson')
   db.execute('INSERT INTO reviews(lesson,state,note,created) VALUES(?,?,?,?)',(identifier,state,note[:2000],now()))
  return dict(status=state,id=identifier,weights_changed=False)
 def local_hint(self,question,language):
  try:
   from offline_dictionary import OfflineDictionary
   dictionary=OfflineDictionary(self.root);stop=set('co to jest jak jaki jaka jakie czy nie dlaczego w z i na o do od sie się what is how why the a an'.split());lines=[];sources=[]
   words=[w for w in dict.fromkeys(re.findall(r'[^\W\d_]+',query_text(question).casefold())) if w not in stop and len(w)>=3][-12:];candidates=[]
   for index,word in enumerate(words):
    rows=dictionary.lookup(word)
    if rows:
     row=rows[0];gloss=next((g for sense in row['senses'] for g in sense.get('glosses',[]) if isinstance(g,str)),None)
     if gloss:candidates.append((row.get('pos') in ('noun','subst'),index,row,gloss))
   for _,_,row,gloss in sorted(candidates,key=lambda item:(item[0],item[1]),reverse=True)[:3]:
    lines.append(row['word']+': '+gloss[:600]);sources.append(dict(url=row['source'],title=row['word'],kind='local_dictionary'))
   if lines:return dict(answer=('Related local information:\n' if language=='en' else 'Powiązane informacje lokalne:\n')+'\n'.join(lines)+('\nWhich part should we work through?' if language=='en' else '\nKtóry element problemu chcesz przeanalizować?'),sources=sources)
  except (OSError,ValueError,ImportError,sqlite3.Error):pass
  return dict(answer=('We can continue offline. State the goal, available data and the point that is unclear; we can break it into smaller steps.' if language=='en' else 'Możemy pracować bez internetu. Podaj cel, dostępne dane i miejsce, które jest niejasne — rozłożymy problem na mniejsze kroki.'),sources=[])
 def wiki(self,question,language):
  host='en.wikipedia.org' if language=='en' else 'pl.wikipedia.org';query=query_text(question)
  base='https://'+host+'/w/api.php?'
  data=self.transport(base+urllib.parse.urlencode(dict(action='query',generator='search',gsrsearch=query,gsrlimit=3,prop='info|pageprops',inprop='url',format='json')),timeout=3)
  pages=sorted(data.get('query',{}).get('pages',{}).values(),key=lambda r:r.get('index',999))[:3]
  pages=[r for r in pages if self.gate.assess(self.gate.frame(query),r.get('snippet',''),r.get('title',''),candidate=True)['decision']=='accept']
  if not pages:return None
  row=next((r for r in pages if r.get('title','').casefold()==query.casefold()),pages[0])
  hits=[dict(title=r['title'],url=r.get('fullurl','https://'+host+'/wiki/'+urllib.parse.quote(r['title'].replace(' ','_')))) for r in pages]
  if 'disambiguation' in row.get('pageprops',{}):return dict(answer=('Choose the intended topic: ' if language=='en' else 'Wybierz, o które znaczenie chodzi: ')+', '.join(r['title'] for r in hits),sources=hits,needs_topic_choice=True,search_limits=dict(results=3,source_pages=0,pagination=False))
  data=self.transport(base+urllib.parse.urlencode(dict(action='query',pageids=row['pageid'],prop='extracts|info',exintro=1,explaintext=1,exchars=1200,inprop='url',format='json')),timeout=3)
  article=next(iter(data.get('query',{}).get('pages',{}).values()),{})
  if not article.get('extract'):return None
  # A redirected title can hide the requested subtopic beyond the lead.
  # Fetch one bounded full-page extract and keep paragraphs naming that subtopic.
  if self.gate.assess(self.gate.frame(question,query),article['extract'],article.get('title',''))['decision']!='accept':
   expanded=self.transport(base+urllib.parse.urlencode(dict(action='query',pageids=row['pageid'],prop='extracts|info',explaintext=1,exchars=10000,inprop='url',format='json')),timeout=3)
   page=next(iter(expanded.get('query',{}).get('pages',{}).values()),{})
   terms=[w.casefold() for w in re.findall(r'[^\W\d_]+',query) if len(w)>3]
   paragraphs=[p.strip() for p in page.get('extract','').split('\n') if p.strip() and not p.lstrip().startswith('==')]
   ranked=sorted(enumerate(paragraphs),key=lambda item:sum(w in item[1].casefold() for w in terms),reverse=True)
   selected=sorted(i for i,p in ranked[:2] if any(w in p.casefold() for w in terms))
   if selected:article['extract']='\n'.join(paragraphs[i] for i in selected)[:1800]
  source=dict(url=article.get('fullurl',hits[0]['url']),title=article.get('title',row['title']),kind='wiki_excerpt')
  return dict(answer=('From Wikipedia: ' if language=='en' else 'Z Wikipedii: ')+source['title']+'\n'+excerpt(article['extract']),sources=[source],search_candidates=hits,search_limits=dict(results=3,source_pages=1,pagination=False))
 def search(self,question,language):
  question=query_text(question)
  try:data=self.transport('https://api.duckduckgo.com/?'+urllib.parse.urlencode(dict(q=question,format='json',no_html=1,skip_disambig=1)),timeout=3)
  except (OSError,ValueError,KeyError,TypeError):data={}
  if data.get('Sponsored') or data.get('IsSponsored'):return None
  host=urllib.parse.urlsplit(str(data.get('AbstractURL',''))).hostname or ''
  if host.endswith(('doubleclick.net','googleadservices.com')):return None
  if data.get('AbstractText') and str(data.get('AbstractURL','')).startswith('https://') and relevant(question,data.get('Heading','')+' '+data['AbstractText']):return dict(answer=excerpt(data['AbstractText']),sources=[dict(url=data['AbstractURL'],title=data.get('Heading','Search result'),kind='search_excerpt')])
  result=web_search(question,language,self.search_transport,gate=self.gate)
  if result and self.gate.frame(question)['intent']=='procedure' and result.get('sources'):
   selected=result['sources'][0]
   try:
    page=self.page_reader(selected['url'])
    result.update(answer=page['answer'],sources=[dict(selected,kind='source_page')],source_content_kind=page.get('content_kind','page_excerpt'))
    result['search_limits']=dict(results=3,source_pages=1,pagination=False)
   except (OSError,ValueError):result['source_fetch']='unavailable'
  return result
 def ask(self,question,language='pl',private=False,request=None):
  if not isinstance(question,str) or not 1<=len(question.strip())<=3000 or language not in ('pl','en'):raise ValueError('Provide a question up to 3000 characters and pl/en language')
  self.stage('local');question=question.strip();cfg=self.config();trace=[];provider=cfg['provider'];model=cfg['models'].get(provider,'')
  from .request_frame import procedure_frame
  procedural=procedure_frame(request or question)
  if procedural:question=procedural['query']
  frame=self.gate.frame(request or question,query_text(question));checks=[];partial=None
  def evaluate(result,route):
   sources=result.get('sources',[]);title=' '.join(str(s.get('title','')) for s in sources)
   from answer_resolution import quality
   checked=quality(result,request or question);result['answer_quality']=checked
   audit=self.gate.assess(frame,result.get('answer',''),title,route)
   if not checked['ok']:
    audit=dict(audit,decision='reject',reasons=list(audit.get('reasons',[]))+checked['issues'])
   checks.append(audit);result['evidence_gate']=audit
   return audit['decision']
  from .knowledge_recall import find as recall_knowledge
  with closing(sqlite3.connect(self.path)) as db:
   cached,match_method=recall_knowledge(db,self.gate,question,language)
  if cached:
   identifier,matched_question,answer,sources,review=cached
   result=dict(answer=answer,sources=json.loads(sources))
   if evaluate(result,'approved_local')=='accept':return dict(status='approved_local_knowledge',**result,verification=review,answer_language=language,weights_changed=False,retrieval=dict(method=match_method,lesson_id=identifier,matched_question=matched_question),routing_trace=[dict(route='approved_local',state='answered')],evidence_checks=checks)
   trace.append(dict(route='approved_local',state='evidence_rejected'))
  online=cfg['online'] and not private
  if online and cfg['teacher_enabled'] and provider in PROVIDERS and model and self.keys.present(provider):
   try:
    self.stage('ai');key=self.keys.get(provider)
    if not self.reserve(provider,cfg['daily_limit']):raise RemoteError('Local daily teacher limit reached')
    url,payload,headers=build(provider,model,key,question,language,cfg['max_tokens']);result=parse(provider,self.transport(url,payload,headers,timeout=12))
    decision=evaluate(result,'ai')
    if decision=='accept':
     identifier=self.record(question,provider,model,result['answer'],result['sources'],language);trace.append(dict(route='ai',state='answered'))
     return dict(status='teacher_consultation',**result,answer_language=language,provider=provider,model=model,lesson_id=identifier,knowledge_state='pending_review',weights_changed=False,routing_trace=trace,evidence_checks=checks)
    if decision=='partial':partial=result
    trace.append(dict(route='ai',state='evidence_'+decision))
   except (OSError,ValueError,KeyError,TypeError):trace.append(dict(route='ai',state='unavailable'))
  else:trace.append(dict(route='ai',state='skipped_not_configured_or_offline'))
  if online:
   for name,method in [('wikipedia',self.wiki),('search',self.search)]:
    try:
     self.stage(name);result=method(question,language)
     if result:
      if result.get('needs_topic_choice'):return dict(status='needs_clarification',**result,answer_language=language,routing_trace=trace+[dict(route=name,state='topic_choice')],weights_changed=False)
      decision=evaluate(result,name)
      if decision=='accept':
       self.record(question,name,'',result['answer'],result['sources'],language);return dict(status='knowledge_source_answer',**result,answer_language=language,knowledge_state='source_excerpt_unverified',routing_trace=trace+[dict(route=name,state='answered')],weights_changed=False,evidence_checks=checks)
      if decision=='partial':partial=result
      trace.append(dict(route=name,state='evidence_'+decision));continue
     trace.append(dict(route=name,state='no_result'))
    except (OSError,ValueError,KeyError,TypeError):trace.append(dict(route=name,state='unavailable'))
  if partial:
   labels={'time':('daty lub godziny','a date or time'),'quantity':('wartości liczbowej','a numerical value'),'reason':('wyjaśnienia przyczyny','a causal explanation'),'comparison':('porównania wskazanych pojęć','a comparison of the requested concepts'),'procedure':('kolejnych kroków wykonania','procedure steps'),'requested_year':('danych z podanego roku','data for the requested year'),'superlative':('potwierdzenia wskazanej cechy skrajnej','support for the requested superlative'),'negative_condition':('uwzględnienia warunku wykluczenia','support for the exclusion condition'),'source_content':('treści źródła','source content'),'explanatory_content':('wyjaśnienia zamiast powtórzenia hasła','an explanation beyond repeating the topic')}
   missing=partial['evidence_gate']['missing_slots'];detail=', '.join(labels.get(k,(k,k))[language=='en'] for k in missing)
   answer=('Related material found, but it lacks '+detail+'. Can you provide more context or another source?' if language=='en' else 'Znalazłem powiązany materiał, ale brakuje w nim '+detail+'. Podasz dodatkowy kontekst lub inne źródło?')
   return dict(status='needs_clarification',answer=answer,sources=partial.get('sources',[]),missing=missing,evidence_gate=partial['evidence_gate'],evidence_checks=checks,answer_language=language,routing_trace=trace,weights_changed=False)
  self.stage('local');result=self.offline(question,language);evaluate(result,'offline')
  if result['evidence_gate']['decision']=='reject':result['answer']='No matching answer found. Provide more context or a source address.' if language=='en' else 'Nie znalazłem odpowiedzi zgodnej z pytaniem. Podaj dodatkowy kontekst lub adres źródła.';result['sources']=[]
  return dict(status='offline_suggestion',**result,answer_language=language,routing_trace=trace+[dict(route='offline',state='suggestion')],weights_changed=False,evidence_checks=checks,search_url='https://duckduckgo.com/?'+urllib.parse.urlencode(dict(q=question)))
 def manage(self,data):
  action=data.get('action','status')
  if action=='status':return self.status()
  if action=='save':return self.save({k:v for k,v in data.items() if k!='action'})
  if action=='clear_key':
   if data['provider'] in PROVIDERS:self.keys.clear(data['provider'])
   return self.status()
  if action=='models':
   provider=data['provider']
   if provider not in PROVIDERS or not self.keys.present(provider):return dict(models=[],status='not_configured')
   return dict(models=available_models(provider,self.keys.get(provider),self.transport))
  if action=='ask':return self.ask(data.get('question',''),data.get('language','pl'),private=bool(data.get('private',False)))
  if action=='lessons':return dict(lessons=self.lessons())
  if action=='review':return self.review(data['id'],data['state'],data.get('note',''))
  if action=='export':return dict(records=[r for r in self.lessons() if r['state']=='approved_by_user'],weights_changed=False)
  raise ValueError('Unknown teacher action')
