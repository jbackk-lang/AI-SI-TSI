"""TSI application coordinator; legacy language models are never imported."""
from pathlib import Path
import json,subprocess,sys,os,re,hashlib,base64,uuid
from store import Store

ROOT=Path(__file__).parent
class Assistant:
 def __init__(self,root=ROOT):
  self.root=Path(root);self.config=json.loads((self.root/'config.json').read_text(encoding='utf-8'));self.engine=(self.root/self.config['engine']).resolve()
  active=json.loads((self.engine/'code/tsi_core/active_system.json').read_text(encoding='utf-8'))
  if active['language_sha']!=self.config['core_sha256']:raise ValueError('Zmienił się aktywny rdzeń TSI. Sprawdź konfigurację.')
  self.model_id=active['model_id'];self.store=Store(self.root/'runtime/memory.sqlite')
  from language_service import LanguageService
  self.language=LanguageService(self.root)
  from skills_service import SkillsService
  self.skills=SkillsService(self)
  from dialogue_service import DialogueService
  self.dialogue=DialogueService(self)
  sys.path.insert(0,str(self.root/'modules'))
  from si_local_files import LocalFiles
  self.files=LocalFiles(self.root/'runtime/allowed-paths.json')
 def status(self):return dict(trained_request_model=json.loads((self.root/'artifacts/requests_protected/active.json').read_text(encoding='utf-8')),context_retention='until_explicit_reset_or_replacement',quantized_index_turns=256,name='TSI',model_id=self.model_id,modules=['Rozmowa i zadania','Matematyka','Kalkulator naukowy','Plany działań','Kod z katalogu','Relacje','Rdzeń i logika','Słownik i budowa zdań','Dokumenty','Pamięć','Źródła','Pliki','Daty'],dictionary=self.language.stats(),memory=self.store.counts(),legacy_models_loaded=False,trained_skill_model=json.loads((self.root/'artifacts/skills/active.json').read_text(encoding='utf-8')))
 def worker(self,request):
  env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
  try:p=subprocess.run([sys.executable,'-X','utf8','-B',str(self.root/'engine_worker.py')],input=json.dumps(dict(engine=str(self.engine),request=request)),capture_output=True,text=True,encoding='utf-8',timeout=45,env=env,cwd=self.root)
  except subprocess.TimeoutExpired:raise ValueError('Obliczenie przekroczyło 45 sekund. Uprość zadanie.')
  try:result=json.loads(p.stdout)
  except ValueError:raise ValueError('Nie udało się uruchomić silnika TSI. Sprawdź dziennik i zależności.')
  if p.returncode or result.get('error'):raise ValueError(result.get('error','Błąd silnika TSI.'))
  if request.get('operation') in ('calculation','scientific'):
   field='text' if request['operation']=='calculation' else 'command'
   payload={k:result[k] for k in ('answer','result','domain','plot') if k in result}
   digest=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
   result['execution_record']={'schema':'tsi.computation/1','operation':request['operation'],field:request[field],'result_sha256':digest,'result_fields':sorted(payload)}
  return result
 def handle(self,data,session='local'):
  if not isinstance(data,dict):raise ValueError('Podaj dane zadania.')
  data={k:v for k,v in data.items() if not k.startswith('_')}
  text=data.get('text','')
  if not isinstance(text,str) or len(text)>12000:raise ValueError('Wpisz do 12 000 znaków.')
  response_language=data.get('response_language')
  if response_language is not None and response_language not in ('pl','en'):raise ValueError('Response language must be pl or en.')
  from understanding import prepare
  data['_understanding']=prepare(self,text,data,session)
  mode=data.get('mode','auto');result=self.route(mode,text.strip(),data,session)
  if data['_understanding']['goal'] in ('self_audit','self_audit_candidate') and not result.get('learned_audit') and not result.get('self_validation_request'):
   data['_understanding']['goal']=result.get('learned_request',{}).get('intent') or result.get('dialogue',{}).get('intent') or 'recognized_handler'
   data['_understanding']['audit_suppressed']='recognized_existing_handler'
  result['understanding']=dict(data['_understanding'],execution_status=result.get('status'))
  if not result.get('dialogue') and result.get('status')!='needs_clarification':
   previous_state=self.dialogue.state(session) or {}
   if not (previous_state.get('source_text') or previous_state.get('text')):self.dialogue.state(session,{})
  if 0<len(text)<=1000 and mode not in ('register','files','read','source'):result['language_analysis']=self.language.analyze(text)
  if not result.get('self_validation_request'):
   from self_validation import assess
   result['self_validation']=assess(self,result,session)
  if response_language is not None:
   from response_language import localize
   result=localize(result,response_language)
  from quantized_dialogue import QuantizedDialogue
  from dialogue_policy import DialoguePolicy
  if not hasattr(self,'_dialogue_policy'):self._dialogue_policy=DialoguePolicy(self.root)
  if not hasattr(self,'_quantized_dialogue'):self._quantized_dialogue=QuantizedDialogue(self._dialogue_policy)
  if result.get('dialogue',{}).get('intent')=='reset':self.store.state(session,'khipu_dialogue_v1',{'turns':[]})
  else:result['dialogue_quantization']=self._quantized_dialogue.append(self,session,text,result.get('answer',''))
  from context_memory import memory
  registry=memory(self,session)
  if result.get('id') and (result.get('status')=='saved' or result.get('dialogue',{}).get('intent')=='remember'):
   from context_memory import register_note
   register_note(registry,result['id'])
  if result.get('status')=='source_read':
   import hashlib
   meta=(result.get('sources') or [{}])[0];body=result.get('answer','')
   registry.add_source({'name':meta.get('url','Źródło internetowe'),'reader':'web_source','origin':meta.get('url'),'authority':'unverified_web_material','sha256':meta.get('sha256') or hashlib.sha256(body.encode()).hexdigest(),'paragraphs':[[meta.get('url','Źródło'),body]],'checked_at':meta.get('checked_at')},'web_source')
  registry.response(text,result)
  result['context_summary']={'sources':len(registry.sources()),'versioned':True}
  self.store.log(session,{k:v for k,v in data.items() if k!='files' and not k.startswith('_')},result)
  return result
 def route(self,mode,text,data,session):
  if mode=='signals':
   from signal_analysis import analyze
   return analyze(self,text,data)
  if mode=='audit':
   from self_validation import check_last
   return check_last(self,session,data.get('response_language','pl'))
  from dialogue_service import is_reset
  if mode=='auto' and is_reset(text):return self.dialogue.handle(text,session)
  if mode=='auto' and (data.get('use_material') is True or (self.dialogue.state(session) or {}).get('text')):
   from request_reader import route as request_route
   conversational=request_route(self,text,data,session,allowed_goals={'capabilities','document_help'})
   if conversational is not None:return conversational
  if mode=='auto' and data.get('use_material') is True:
   calculation=self.skills.calculation(text)
   if calculation is not None:return calculation
   if data['_understanding']['goal']!='source_question':
    from time_matrix import route as time_route
    temporal=time_route(self,text,data)
    if temporal and temporal.get('time_result'):return temporal
  if mode=='documents' or (mode=='auto' and data.get('use_material') is True and data.get('_understanding',{}).get('goal') not in ('self_audit','self_audit_candidate')):
   from document_material import answer,manage,active_sources
   if data.get('paths') and not active_sources(self,session):manage(self,{'paths':data['paths']},session)
   return answer(self,text,session,response_language=data.get('response_language','pl'))
  if mode=='auto':
   from time_matrix import route as time_route
   temporal=time_route(self,text,data)
   if temporal is not None:return temporal
   if self.store.state(session,'symbolic_function_v1') and re.fullmatch(r'\s*[xyzXYZ]\s*=.+',text,re.S):
    from symbolic_functions import route as function_route
    return function_route(self,text,session,data.get('response_language','pl'))
   conversation=self.dialogue.handle(text,session)
   if conversation is not None and data.get('_understanding',{}).get('goal') in ('self_audit','self_audit_candidate') and conversation.get('dialogue',{}).get('intent') in ('meaning_question','grounded_question','transformer_context'):conversation=None
   if conversation is not None:
    if conversation.get('status')=='needs_clarification' and conversation.get('dialogue',{}).get('intent') in ('meaning_question','grounded_question'):
     from document_material import active_sources,answer
     sources=active_sources(self,session,allow_documents=data.get('use_material') is not False)
     if sources:return answer(self,text,session,sources=sources,response_language=data.get('response_language','pl'))
    return conversation
   restored=self.skills.auto(text,data,session)
   if restored is not None:return restored
   prefixes={'zapamiętaj:':'remember','zapamietaj:':'remember','przypomnij:':'memory','pamięć:':'memory','pamiec:':'memory','policz:':'math','oblicz:':'math','zadanie:':'story','daty:':'dates','źródło:':'source','zrodlo:':'source'}
   match=next(((p,m) for p,m in prefixes.items() if text.casefold().startswith(p)),None)
   if match:prefix,mode=match;text=text[len(prefix):].strip()
   elif re.fullmatch(r'[\d\s.,+*/()^²³×÷−=x-]+',text) and re.search(r'\d',text):mode='math'
   elif text.casefold().startswith('fakty:') or data.get('facts') is not None:mode='core'
   elif self.store.facts(session) and re.match(r'(?i)^(czy|sprawdź|sprawdz|what|is|are|check)\b',text) and any(re.search(r'\b'+re.escape(name)+r'\b',text) for name,_ in self.store.facts(session)):mode='core'
   else:
    from si_dates import looks_like,special
    if looks_like(text) and not (special(text) and special(text)[0]=='holiday'):mode='dates'
    elif re.search(r'(?i)\b(liczb\w*|sum[ayę]|iloczyn\w*|iloraz\w*|różnic\w*|rownani\w*|równani\w*|objęto\w*|obw[oó]d\w*|średnic\w*|cięciw\w*|okręg\w*|koł[ao]|trójkąt\w*|prostokąt\w*|kwadrat\w*)\b',text):mode='story'
    elif re.fullmatch(r'(?i)(hej|cześć|czesc|dzień dobry|witaj|hello|help|pomoc|co potrafisz)[.!? ]*',text):return dict(status='ready',answer='Jestem TSI. Pomagam w obliczeniach, zadaniach, dokumentach, pamięci, źródłach i datach. Wybierz dział albo napisz np. „policz: 2+2”, „zapamiętaj: termin = 5 listopada” lub „przypomnij: termin”.')
    else:
     if data.get('_understanding',{}).get('goal')=='self_audit':
      from self_validation import check_last
      result=check_last(self,session,data.get('response_language','pl'));result['learned_audit']=data['_understanding']['audit_decision'];return result
     if data.get('_understanding',{}).get('goal')=='self_audit_candidate':
      en=data.get('response_language')=='en'
      return {'status':'needs_clarification','answer':'I am not sure whether you mean my previous answer. To check it, choose Check response; otherwise provide the text or result you want checked.' if en else 'Nie mam pewności, czy chodzi o moją poprzednią odpowiedź. Jeśli tak, wybierz „Sprawdź odpowiedź”; w innym wypadku podaj tekst albo wynik do oceny.','answer_language':'en' if en else 'pl','self_validation_request':True,'learned_audit':data['_understanding']['audit_decision']}
     from learned_conversation import route as learned_route
     learned=learned_route(self,text,data,session)
     if learned is not None:return learned
     return self.dialogue.unhandled(text)
  if mode in ('scientific','code','graph'):
   if mode=='code':return self.skills.code(text)
   if mode=='graph':return self.skills.graph(text,data,session)
   from command_reader import scientific
   result=self.worker(dict(operation='scientific',command=scientific(text) or 'evaluate '+text))
  elif mode=='math':
   from command_reader import scientific
   from plan_reader import parse
   command=scientific(text)
   if parse(text):return self.skills.plan(text)
   result=self.worker(dict(operation='scientific',command=command)) if command else self.worker(dict(operation='calculation',text=text))
  elif mode=='story':result=self.worker(dict(operation='story',text=text))
  elif mode=='academic':result=self.worker({**data,'mode':data.get('academic_mode','indefinite'),'operation':'academic'})
  elif mode=='core':
   facts=data.get('facts');instruction=text
   if text.casefold().startswith('fakty:'):
    m=re.fullmatch(r'(?is)fakty:\s*(.*?)\s*\n?pytanie:\s*(.+)',text)
    if not m:raise ValueError('Podaj „Fakty: A=prawda; B=fałsz” oraz „Pytanie: czy A oraz B?”.')
    facts=[];states={'prawda':0,'fałsz':1,'falsz':1,'nieznane':2,'true':0,'false':1,'unknown':2}
    for field in m[1].strip().rstrip('.').split(';'):
     pair=field.strip().split('=')
     if len(pair)!=2 or pair[1].strip().casefold() not in states:raise ValueError('Wartość faktu: prawda, fałsz albo nieznane.')
     facts.append([pair[0].strip(),states[pair[1].strip().casefold()]])
    instruction=m[2].strip()
   facts=self.store.facts(session) if facts is None else facts
   if not isinstance(facts,list) or not 0<len(facts)<=8:raise ValueError('Podaj od 1 do 8 faktów.')
   if any(not isinstance(v,list) or len(v)!=2 or not isinstance(v[0],str) or not re.fullmatch(r'[A-Za-z]{1,16}',v[0]) or type(v[1]) is not int or v[1] not in (0,1,2) for v in facts):raise ValueError('Fakty: nazwa 1–16 liter A–Z i stan 0, 1 lub 2.')
   if len({v[0] for v in facts})!=len(facts):raise ValueError('Nazwa faktu nie może się powtarzać.')
   if len(instruction)>160:raise ValueError('Pytanie do rdzenia może mieć do 160 znaków.')
   result=self.worker(dict(operation='core',facts=facts,text=instruction,language=data.get('language','pl')));self.store.facts(session,facts)
  elif mode=='documents':
   paths=data.get('paths') or [data.get('path','')]
   if not isinstance(paths,list) or not 1<=len(paths)<=10:raise ValueError('Wybierz do 10 dokumentów.')
   checked=[self.files.checked(p) for p in paths]
   for p in checked:
    if not p.is_file() or p.suffix.lower() not in ('.txt','.md','.pdf','.docx') or p.stat().st_size>8*1024*1024:raise ValueError('Wybierz dokument TXT, MD, PDF lub DOCX do 8 MB.')
   if not text:raise ValueError('Podaj pytanie do dokumentów.')
   try:p=subprocess.run([sys.executable,'-X','utf8','-B',str(self.root/'document_worker.py')],input=json.dumps({'paths':[str(p) for p in checked],'text':text}),text=True,encoding='utf-8',capture_output=True,timeout=30,cwd=self.root)
   except subprocess.TimeoutExpired:raise ValueError('Odczyt dokumentów przekroczył 30 sekund.')
   try:result=json.loads(p.stdout)
   except ValueError:raise ValueError('Nie udało się odczytać dokumentów.')
   if p.returncode or result.get('error'):raise ValueError(result.get('error','Nie udało się odczytać dokumentów.'))
  elif mode=='remember':
   if '=' not in text:raise ValueError('Zapisz „nazwa = treść”.')
   title,body=text.split('=',1);title=title.strip();body=body.strip()
   if not title or not body:raise ValueError('Podaj nazwę i treść wpisu.')
   key=self.store.add('user_note',title,body,{'status':'user_provided'});result=dict(status='saved',answer='Zapisano: '+title,id=key)
  elif mode=='language':
   analysis=self.language.analyze(text)
   if analysis['status']=='analyzed':
    conditions=analysis['constraints'];labels={'top':'pokrywka','bottom':'dno'}
    if conditions:
     result=dict(status='language_analyzed',answer='Odczytane warunki: '+', '.join(labels.get(k,k)+' — '+('uwzględnij' if v else 'pomiń') for k,v in conditions.items()),constraints=conditions)
    else:
     frames=analysis.get('sentence_case_matrix',{}).get('frames',[])
     result=dict(status='language_analyzed',answer='Rozpoznano strukturę zdania na podstawie przypadków i uzgodnień. '+('Czynność: '+frames[0].get('action_lemma',frames[0]['action'])+'.' if frames else ''),sentence_case_matrix=analysis.get('sentence_case_matrix',{}))
   else:
    words=[t['text'] for t in analysis['tokens'] if t['analyses']]
    result=dict(status='language_partial',answer='Rozpoznane formy: '+(', '.join(words) or 'brak w matrycy')+'. Szczegóły pokazują części mowy, role i brakujące dopasowania.')
  elif mode=='memory':
   query=text+' '+' '.join(self.language.lemmas(text));rows=self.store.search(query);result=dict(status='memory_results',answer='Znaleziono wpisów: '+str(len(rows)) if rows else 'Nie znalazłem pasującego wpisu w pamięci.',records=rows)
  elif mode=='source':
   from si_internet import read_page
   page=read_page(text);self.store.add('source',page['url'],page['excerpt'],{k:v for k,v in page.items() if k!='excerpt'});result=dict(status='source_read',answer=page['excerpt'],sources=[{k:v for k,v in page.items() if k!='excerpt'}])
  elif mode=='dates':
   from si_dates import handle,special
   if special(text) and special(text)[0]=='holiday':raise ValueError('Ten dział oblicza daty i odstępy czasu. Podaj datę oraz liczbę dni lub miesięcy.')
   result=handle(text)
  elif mode=='register':result=self.files.register(text)
  elif mode=='files':result=self.files.listing(text)
  elif mode=='read':result=self.files.read(text)
  else:raise ValueError('Wybierz obsługiwany dział.')
  if 'answer' not in result:
   answers=result.get('answers',[])
   result['answer']='\n'.join(str(v.get('text','')) for v in answers) or result.get('reason') or result.get('message') or ('Rozwiązania: '+json.dumps(result['solutions'],ensure_ascii=False) if result.get('solutions') else 'Wynik znajduje się w szczegółach.')
  return result
 def upload(self,items):
  if not isinstance(items,list) or not 1<=len(items)<=10:raise ValueError('Wybierz od 1 do 10 plików.')
  decoded=[]
  for item in items:
   name=item.get('name','');suffix=Path(name).suffix.lower()
   if suffix not in ('.txt','.md','.pdf','.doc','.docx','.csv'):raise ValueError('Obsługiwane pliki: TXT, DOC, DOCX, PDF, MD, CSV.')
   try:body=base64.b64decode(item['data'],validate=True)
   except (ValueError,KeyError):raise ValueError('Nieprawidłowa zawartość pliku.')
   if len(body)>8*1024*1024:raise ValueError('Plik przekracza 8 MB.')
   decoded.append((suffix,body,name.replace('\\','/').split('/')[-1][:160]))
  if sum(len(b) for _,b,_ in decoded)>32*1024*1024:raise ValueError('Łącznie wybierz do 32 MB.')
  folder=self.root/'runtime/uploads'/uuid.uuid4().hex;folder.mkdir(parents=True)
  self.files.register(str(folder.resolve()));rows=[]
  for i,(suffix,body,name) in enumerate(decoded,1):
   safe=re.sub(r'[^\w .-]','_',name).strip(' .') or ('dokument'+suffix);path=folder/(str(i)+'-'+safe);path.write_bytes(body);rows.append(dict(name=name,path=str(path.resolve())))
  return dict(files=rows,answer='Wczytano plików: '+str(len(rows)))
