"""TSI application coordinator; legacy language models are never imported."""
from pathlib import Path
import json,subprocess,sys,os,re,hashlib,base64,uuid,time
from store import Store

ROOT=Path(__file__).parent
class Assistant:
 RUNTIME_REVISION="2026-12-28-answer-feedback-23"
 def __init__(self,root=ROOT):
  self.root=Path(root);self.config=json.loads((self.root/'config.json').read_text(encoding='utf-8'));self.engine=(self.root/self.config['engine']).resolve()
  active=json.loads((self.engine/'code/tsi_core/active_system.json').read_text(encoding='utf-8'))
  if active['language_sha']!=self.config['core_sha256']:raise ValueError('Zmienił się aktywny rdzeń TSI. Sprawdź konfigurację.')
  self.model_id=active['model_id'];self.store=Store(self.root/'runtime/memory.sqlite')
  from tsi_teacher.evidence_gate import EvidenceGate
  self.evidence_gate=EvidenceGate(self.root)
  from language_service import LanguageService
  self.language=LanguageService(self.root)
  from skills_service import SkillsService
  self.skills=SkillsService(self)
  from dialogue_service import DialogueService
  self.dialogue=DialogueService(self)
  sys.path.insert(0,str(self.root/'modules'))
  from si_local_files import LocalFiles
  self.files=LocalFiles(self.root/'runtime/allowed-paths.json')
 def status(self):return dict(grounded_sentence=__import__('grounded_sentence_service').describe(self),truth_readout=self.truth_readout().describe(),offline_dictionary=json.loads((self.root/'data/offline_dictionary/manifest.json').read_text(encoding='utf-8')),learned_logic=json.loads((self.root/'artifacts/learned_logic/active.json').read_text(encoding='utf-8')),trained_request_model=json.loads((self.root/'artifacts/requests_protected/active.json').read_text(encoding='utf-8')),context_retention='until_explicit_reset_or_replacement',quantized_index_turns=256,name='TSI',model_id=self.model_id,modules=['Rozmowa i zadania','Matematyka','Kalkulator naukowy','Plany działań','Kod z katalogu','Relacje','Rdzeń i logika','Słownik i budowa zdań','Dokumenty','Pamięć','Źródła','Pliki','Daty'],dictionary=self.language.stats(),memory=self.store.counts(),legacy_models_loaded=False,trained_skill_model=json.loads((self.root/'artifacts/skills/active.json').read_text(encoding='utf-8')))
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
 def incubator(self):
  if not hasattr(self,'_memory_incubator'):
   from memory_incubator_service import MemoryIncubatorService
   self._memory_incubator=MemoryIncubatorService(self)
  return self._memory_incubator
 def lexicon(self):
  if not hasattr(self,'_lexicon_service'):
   from lexicon_service import LexiconService
   self._lexicon_service=LexiconService(self)
  return self._lexicon_service
 def truth_readout(self):
  if not hasattr(self,'_truth_readout'):
   from truth_readout_service import TruthReadoutService
   self._truth_readout=TruthReadoutService(self)
  return self._truth_readout
 def handle(self,data,session='local',memory_profile=None):
  started=time.perf_counter()
  if not isinstance(data,dict):raise ValueError('Podaj dane zadania.')
  data={k:v for k,v in data.items() if not k.startswith('_')}
  data['_memory_profile']=memory_profile or session
  text=data.get('text','')
  if not isinstance(text,str) or len(text)>12000:raise ValueError('Wpisz do 12 000 znaków.')
  response_language=data.get('response_language')
  if response_language is not None and response_language not in ('pl','en'):raise ValueError('Response language must be pl or en.')
  if data.get('mode','auto')=='auto' and text.strip():
   from answer_feedback import AnswerFeedbackMemory
   correction=AnswerFeedbackMemory(self.store).lookup(data['_memory_profile'],text)
   if correction and correction.get('state')=='conflict':
    answer='There are conflicting saved corrections for this exact question. Choose one of the versions shown below.' if response_language=='en' else 'Mam kilka różnych poprawek do tego samego pytania. Nie wybiorę jednej bez Twojego rozstrzygnięcia. Wybierz jedną z proponowanych wersji poniżej.'
    result={'status':'needs_clarification','answer':answer,'correction_memory':correction,'answer_language':response_language or 'pl'}
    self.store.log(session,{'mode':'auto','text':text},result)
    return result
   if correction and correction.get('state')=='approved_by_user':
    result={'status':'user_corrected_answer','answer':correction['answer'],'answer_language':response_language or 'pl','correction_memory':{k:v for k,v in correction.items() if k!='answer'},'weights_changed':False}
    self.store.log(session,{'mode':'auto','text':text},result)
    return result
  from geometry_dialogue import AREA_STATE, STATE as geometry_key, reply as geometry_reply
  from event_plan_dialogue import KEY as event_key, reply as event_reply
  from dialogue_service import is_reset
  if data.get('mode','auto')=='auto' and is_reset(text):
   for key in (AREA_STATE,geometry_key,event_key):self.store.state(session,key,{})
  else:
   geometry=geometry_reply(self,text,data,session)
   if geometry is not None:
    self.store.log(session,{'mode':'auto','text':text},geometry)
    return geometry
   event=event_reply(self,text,data,session)
   if event is not None:
    self.store.log(session,{'mode':'auto','text':text},event)
    return event
  if data.get('mode','auto')=='auto' and not data.get('use_material'):
   from chat_task_mode import resolve
   requested=resolve(text)
   if requested:
    data['mode'],text=requested
    data['text']=text
  if data.get('mode')=='signals' and 'signal_audio' in data:
   from signal_analysis import analyze
   from signal_audio import recording_followup
   role=data.get('signal_audio_role','measurement')
   rpm=data.get('signal_audio_rpm')
   if role not in ('measurement','reference') or rpm is not None and (type(rpm) not in (int,float) or not 1<=rpm<=30000):
    raise ValueError('Nieprawidłowa rola nagrania lub wartość obrotów / Invalid recording role or RPM.')
   previous=[]
   for entry in reversed(self.store.history(session)):
    response=entry['response']
    if response.get('dialogue',{}).get('intent')=='reset':break
    if 'audio' in response:previous.append(response['audio'])
   result=analyze(self,text,data)
   result=recording_followup(result,previous,data.get('signal_audio_profile','engine'),role,rpm)
   result['response_timing']={'application_ms':round((time.perf_counter()-started)*1000,3)}
   self.store.log(session,{'mode':'signals','text':text,'response_language':response_language},result)
   return result
  if data.get('mode')=='wikimemory':
   from wiki_memory.service import respond
   result=respond(self.root,text,response_language or 'pl')
   result['response_timing']={'application_ms':round((time.perf_counter()-started)*1000,3)}
   self.store.log(session,{'mode':'wikimemory','text':text},result)
   return result
  if data.get('mode','auto')=='auto' and not data.get('use_material') and not (self.dialogue.state(session) or {}).get('source_text'):
   from integrated_math.mathematics_reference import reply as math_reference
   reference=math_reference(self.root/'integrated_math',text,response_language or 'pl')
   if reference is not None:
    reference['response_timing']={'application_ms':round((time.perf_counter()-started)*1000,3)}
    self.store.log(session,{'mode':'auto','text':text},reference)
    if reference.get('triangle'):
     self.store.state(session,geometry_key,dict(profile=data['_memory_profile'],triangle=reference['triangle']))
    return reference
  from tsi_capabilities import reply as capabilities_reply
  capability=capabilities_reply(self,text,data,session)
  if capability is not None:
   capability['response_timing']={'application_ms':round((time.perf_counter()-started)*1000,3)}
   self.store.log(session,{'mode':'auto','text':text},capability)
   return capability
  from water_dialogue import reply as water_dialogue_reply
  lesson=water_dialogue_reply(self,text,data,session)
  if lesson is not None:
   lesson['answer_language']='pl'
   lesson['response_timing']={'application_ms':round((time.perf_counter()-started)*1000,3)}
   self.store.log(session,{'mode':'auto','text':text},lesson)
   return lesson
  from water_knowledge import reply as water_knowledge_reply
  explanation=water_knowledge_reply(self.root,text,data)
  if explanation is not None:
   explanation['response_timing']={'application_ms':round((time.perf_counter()-started)*1000,3)}
   self.store.log(session,{'mode':'auto','text':text},explanation)
   return explanation
  from observation_dialogue import reply as observation_dialogue_reply
  observation=observation_dialogue_reply(self,text,data,session)
  if observation is not None:
   observation['response_timing']={'application_ms':round((time.perf_counter()-started)*1000,3)}
   self.store.log(session,{'mode':'auto','text':text},observation)
   return observation
  from knowledge_dialogue import reply as knowledge_reply
  knowledge_dialogue=knowledge_reply(self,text,data,session)
  if knowledge_dialogue is not None:
   knowledge_dialogue['response_timing']={'application_ms':round((time.perf_counter()-started)*1000,3)}
   self.store.log(session,{'mode':'auto','text':text},knowledge_dialogue)
   return knowledge_dialogue
  from philosophy_dialogue import reply as philosophy_reply
  philosophy=philosophy_reply(self,text,data,session)
  if philosophy is not None:
   philosophy['response_timing']={'application_ms':round((time.perf_counter()-started)*1000,3)}
   self.store.log(session,{'mode':'auto','text':text},philosophy)
   return philosophy
  from curiosity_composer import reply as curiosity_composer_reply
  composed_question=curiosity_composer_reply(self,text,data,session)
  if composed_question is not None:
   composed_question['response_timing']={'application_ms':round((time.perf_counter()-started)*1000,3)}
   self.store.log(session,{'mode':'auto','text':text},composed_question)
   return composed_question
  from water_curiosity import reply as water_curiosity_reply
  missing=water_curiosity_reply(self.root,text,data)
  if missing is not None:
   missing['response_timing']={'application_ms':round((time.perf_counter()-started)*1000,3)}
   self.store.log(session,{'mode':'auto','text':text},missing)
   return missing
  from local_fact_chain import reply as fact_chain_reply
  chain=fact_chain_reply(self.root,text,data)
  if chain is not None:
   chain['response_timing']={'application_ms':round((time.perf_counter()-started)*1000,3)}
   self.store.log(session,{'mode':'auto','text':text},chain)
   return chain
  from local_knowledge import route as local_knowledge_route
  knowledge=local_knowledge_route(self.root,text,data)
  if knowledge is not None:
   knowledge['response_timing']={'application_ms':round((time.perf_counter()-started)*1000,3)}
   self.store.log(session,{'mode':'auto','text':text},knowledge)
   return knowledge
  from courtesy import reply as courtesy_reply
  polite=courtesy_reply(text,response_language or 'pl') if data.get('mode','auto')=='auto' else None
  if polite is not None:
   polite['response_timing']={'application_ms':round((time.perf_counter()-started)*1000,3)}
   self.store.log(session,{k:v for k,v in data.items() if k!='files' and not k.startswith('_')},polite)
   return polite
  from understanding import prepare
  data['_understanding']=prepare(self,text,data,session)
  mode=data.get('mode','auto')
  from grounded_sentence_service import command as native_source_command
  from request_contract import route as request_contract_route
  from conversation_control import route as conversation_control_route
  control_result=conversation_control_route(self,text,data,session) if mode=='auto' else None
  if mode=='auto' and control_result is None:
   from gf_sentence import route as sentence_plan_route
   control_result=sentence_plan_route(self,text,data,session)
  from problem_frames import route as problem_frame_route
  from math_request_tools import route as math_request_route
  math_request_result=math_request_route(self,text,data,session) if mode=='auto' and control_result is None else None
  problem_result=math_request_result if math_request_result is not None else problem_frame_route(self,text,data,session) if mode=='auto' and control_result is None else None
  contract_result=control_result if control_result is not None else problem_result
  if mode=='auto' and contract_result is None:
   from working_conversation import route as working_conversation_route
   contract_result=working_conversation_route(self,text,data,session)
   if contract_result is not None:data['_understanding']['goal']='working_conversation'
   else:contract_result=request_contract_route(self,text,data,session)
  if contract_result and contract_result.get('request_decision'):data['_understanding'].update(goal=contract_result['request_decision']['act']+':'+contract_result['request_decision']['topic'],decision_frame=contract_result['request_decision'])
  native_source_result=contract_result if contract_result is not None else native_source_command(self,text,data,session) if mode=='auto' else None
  from tsi_teacher.request_frame import procedure_frame
  procedural=procedure_frame(text) if mode=='auto' and not data.get('use_material') else None
  from plan_reader import parse as explicit_arithmetic
  active_context=self.dialogue.state(session) or {}
  concrete_arithmetic=explicit_arithmetic(text) is not None
  grounded_followup=bool(active_context.get('source_text') or active_context.get('text')) and bool(re.match(r'(?i)^(kto|kogo|komu|co|czego|czym|czy|kiedy|gdzie|ile|dlaczego|who|whom|what|when|where|why|how)\b',text))
  from context_turns import before as context_turn
  context_result=context_turn(self,text,data,session) if mode=='auto' and not procedural and native_source_result is None else None
  from tsi_teacher.web_search import explicit_web_search
  explicit_search=mode=='auto' and explicit_web_search(text)
  lexical=None if native_source_result is not None or context_result is not None or mode=='auto' and (concrete_arithmetic or grounded_followup or explicit_search or procedural) else self.lexicon().before_route(text.strip(),data,session,memory_profile or session)
  if mode=='auto' and not data.get('use_material') and native_source_result is None and context_result is None and not (concrete_arithmetic or grounded_followup or explicit_search or procedural) and (lexical is None or lexical.get('status')=='needs_clarification'):
   from wiki_memory.service import respond
   fact=respond(self.root,text,response_language or 'pl')
   if fact.get('status') in ('wiki_fact','unknown_property','ambiguous'):
    fact['response_timing']={'application_ms':round((time.perf_counter()-started)*1000,3)}
    self.store.log(session,{'mode':'auto','text':text},fact)
    return fact
  unknown_identifier=bool(lexical and lexical.get('status')=='needs_clarification' and re.fullmatch(r'[A-Z][A-Z0-9]{2,}(?:-[A-Z0-9]+)*',lexical.get('lexical_understanding',{}).get('word','')) and not data.get('use_material'))
  result=native_source_result if native_source_result is not None else context_result if context_result is not None else self.teacher_lookup(text,data,session) if explicit_search or unknown_identifier else lexical if lexical is not None else self.route(mode,text.strip(),data,session)
  if result.get('status') in ('local_dictionary_answer','lexical_definition','lexical_meaning_selected','dictionary_evidence') and not result.get('evidence_gate'):
   from tsi_teacher.web_search import query_text
   entry=result.get('lexical_understanding',{}).get('word') or result.get('dictionary',{}).get('query') or query_text(text)
   origin='dictionary_example' if result.get('status')=='dictionary_evidence' else 'local_dictionary'
   audit=self.evidence_gate.assess(self.evidence_gate.frame(text,entry),result.get('answer',''),title=entry,source=origin)
   result['evidence_gate']=audit
   if audit['decision']!='accept':result=self.dialogue.unhandled(text) or self.teacher_lookup(text,data,session)
  from answer_resolution import resolve as resolve_answer
  result=resolve_answer(self,text,data,session,result)
  if lexical is not None:data['_understanding']['goal']='lexical_definition'
  if not result.get('conversation_memory') and result.get('execution_record',{}).get('schema')!='tsi.polish-sentence-plan/1':
   if not result.get('teacher_route') and not result.get('lexical_understanding'):result=self.incubator().apply(text.strip(),data,session,memory_profile or session,result)
   result=self.lexicon().observe_unknown(text.strip(),data,session,memory_profile or session,result)
   if not result.get('teacher_route'):result=self.truth_readout().apply(text.strip(),data,session,memory_profile or session,result)
  result=resolve_answer(self,text,data,session,result)
  if data['_understanding']['goal'] in ('self_audit','self_audit_candidate') and not result.get('learned_audit') and not result.get('self_validation_request'):
   data['_understanding']['goal']=result.get('learned_request',{}).get('intent') or result.get('dialogue',{}).get('intent') or 'recognized_handler'
   data['_understanding']['audit_suppressed']='recognized_existing_handler'
  result['understanding']=dict(data['_understanding'],execution_status=result.get('status'),explicit_arithmetic=concrete_arithmetic,grounded_followup=grounded_followup)
  if not result.get('dialogue') and result.get('status')!='needs_clarification':
   previous_state=self.dialogue.state(session) or {}
   if not (previous_state.get('source_text') or previous_state.get('text')):self.dialogue.state(session,{})
  if 0<len(text)<=1000 and mode not in ('register','files','read','source'):
   from tsi_shared.pending_task import expression as structured_expression
   if not re.search(r'[^\W\d_]',text,re.UNICODE) or structured_expression(text) is not None:
    result['language_analysis']=dict(status='not_applicable',input_type='structured_math')
   else:
    try:result['language_analysis']=self.language.analyze(text)
    except (ValueError,KeyError,TypeError) as error:
     result['language_analysis']=dict(status='unavailable',reason=type(error).__name__,execution_preserved=True)
  if not result.get('self_validation_request'):
   from self_validation import assess
   result['self_validation']=assess(self,result,session)
  if response_language is not None:
   from response_language import localize
   result=localize(result,response_language)
  from timdr_language_service import annotate as annotate_timdr
  result=annotate_timdr(self,text,result,session)
  from quantized_dialogue import QuantizedDialogue
  from dialogue_policy import DialoguePolicy
  if not hasattr(self,'_dialogue_policy'):self._dialogue_policy=DialoguePolicy(self.root)
  if not hasattr(self,'_quantized_dialogue'):self._quantized_dialogue=QuantizedDialogue(self._dialogue_policy)
  if result.get('dialogue',{}).get('intent')=='reset':
   self.store.state(session,'khipu_dialogue_v1',{'turns':[]});self.store.state(session,'pending_tool_task_v1',{})
   for key in ('web_query_v1','lexical_pending_v1','knowledge_source_v1','pending_web_lookup_v1','numeric_problem_v1','numeric_active_v1','numeric_history_v1','compound_motion_v1','working_conversation_v1','gf_sentence_context_v1','gf_location_timeline_v1','gf_timed_places_v1','gf_meetings_v1'):self.store.state(session,key,{})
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
  result['feedback_ref']=registry.response(text,result)
  result['context_summary']={'sources':len(registry.sources()),'versioned':True}
  result.setdefault('response_timing',{})['application_ms']=round((time.perf_counter()-started)*1000,3)
  self.store.log(session,{k:v for k,v in data.items() if k!='files' and not k.startswith('_')},result)
  return result
 def teacher_lookup(self,text,data,session):
  original_request=text
  from tsi_teacher.web_search import contextual_query
  query=contextual_query(text,self.store.state(session,'lexical_pending_v1'),self.store.state(session,'web_query_v1'))
  if not query:return dict(status='needs_clarification',answer='Which term should I search for?' if data.get('response_language')=='en' else 'Jakie słowo mam wyszukać?',teacher_route=True)
  self.store.state(session,'web_query_v1',{'query':query})
  text=query
  from tsi_shared.pending_task import expression as mathematical_expression
  formula=mathematical_expression(text)
  if formula is not None:
   return dict(status='needs_clarification',answer=('What should I do with the expression '+formula+' — evaluate, differentiate or integrate?' if data.get('response_language')=='en' else 'Co mam zrobić ze wzorem '+formula+' — obliczyć wartość, pochodną czy całkę?'),teacher_route=True,external_lookup_skipped='mathematical_expression')
  from tsi_teacher.service import TeacherService
  if not hasattr(self,'_teacher_service'):self._teacher_service=TeacherService(self.root,gate=self.evidence_gate)
  result=self._teacher_service.ask(text,data.get('response_language','pl'),private=bool(data.get('use_material') or data.get('files') or data.get('paths')),request=original_request)
  result['teacher_route']=True
  if result['status'] in ('teacher_consultation','knowledge_source_answer','approved_local_knowledge'):
   sources=result.get('sources',[]);origin=sources[0].get('url','') if sources and result['status']!='teacher_consultation' else ''
   title=sources[0].get('title',text) if sources and result['status']!='teacher_consultation' else result.get('provider','Local knowledge')
   page={'title':title,'url':origin,'excerpt':result['answer'],'sha256':hashlib.sha256(result['answer'].encode()).hexdigest(),'checked_at':time.strftime('%Y-%m-%d')}
   self.store.state(session,'knowledge_source_v1',{'query':text,'page':page,'hits':[],'language':data.get('response_language','pl')})
   from context_memory import memory
   memory(self,session).add_source({'name':title,'reader':'ai_teacher' if result['status']=='teacher_consultation' else 'web_source','origin':origin,'authority':'unverified_ai_material' if result['status']=='teacher_consultation' else 'unverified_web_material','sha256':page['sha256'],'paragraphs':[[title,result['answer']]]},'web_source')
  return result
 def route(self,mode,text,data,session):
  if mode in ('auto','plan'):
   from tsi_shared.tasks import TaskService
   if not hasattr(self,'_task_service'):self._task_service=TaskService(self.root,store=self.store)
   planned=self._task_service.reply(text,data.get('task_context'),session=session,language=data.get('response_language','pl'))
   if planned is not None:
    data.setdefault('_understanding',{})['goal']='matrix_planned_task'
    return planned
  if mode=='auto':
   from tsi_shared.pending_task import expression as structured_expression
   if structured_expression(text) is not None and re.search(r'\b[xyzXYZ]\b',text):return self.teacher_lookup(text,data,session)
   calculation=self.skills.calculation(text,explicit_only=True)
   if calculation is not None:
    data.setdefault('_understanding',{})['goal']='explicit_calculation'
    return calculation
   from tsi_teacher.request_frame import procedure_frame
   procedural=procedure_frame(text) if not data.get('use_material') else None
   if procedural:
    result=self.teacher_lookup(text,data,session);result['request_frame']=procedural
    return result
   active_context=self.dialogue.state(session) or {}
   if not data.get('use_material') and (active_context.get('source_text') or active_context.get('text')) and re.match(r'(?i)^(kto|kogo|komu|co|czego|czym|czy|kiedy|gdzie|ile|dlaczego|who|what|whom|when|where|why|how)\b',text):
    grounded=self.dialogue.handle(text,session)
    if grounded is not None:return grounded
  from learned_logic_service import route as logic_route
  logical=logic_route(self,mode,text,data)
  if logical is not None:return logical
  from offline_dictionary import route as dictionary_route
  dictionary=dictionary_route(self,mode,text,data,session)
  if dictionary is not None:return dictionary
  from definition_facts import route as definition_route
  fact=definition_route(self,mode,text,data,session)
  if fact is not None:return fact
  recalled=self.incubator().recall_before_external_lookup(text,data,session,data.get('_memory_profile',session))
  if recalled is not None:return recalled
  from knowledge_service import route as knowledge_route
  knowledge=knowledge_route(self,text,data,session)
  if knowledge is not None:return knowledge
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
   elif re.fullmatch(r'[\d\s.,+*/()^²³×÷−=xX-]+',text) and re.search(r'\d',text):
    if re.search(r'[xX]',text):return self.teacher_lookup(text,data,session)
    mode='math'
   elif text.casefold().startswith('fakty:') or data.get('facts') is not None:mode='core'
   elif self.store.facts(session) and re.match(r'(?i)^(czy|sprawdź|sprawdz|what|is|are|check)\b',text) and any(re.search(r'\b'+re.escape(name)+r'\b',text) for name,_ in self.store.facts(session)):mode='core'
   else:
    from si_dates import looks_like,special
    if looks_like(text):mode='dates'
    elif re.search(r'(?i)\b(liczb\w*|sum[ayę]|iloczyn\w*|iloraz\w*|różnic\w*|rownani\w*|równani\w*|objęto\w*|obw[oó]d\w*|średnic\w*|cięciw\w*|okręg\w*|koł[ao]|trójkąt\w*|prostokąt\w*|kwadrat\w*)\b',text):mode='story'
    elif re.fullmatch(r'(?i)(hej|cześć|czesc|dzień dobry|witaj|hello|help|pomoc|co potrafisz)[.!? ]*',text):return dict(status='ready',answer='Jestem TSI. Pomagam w obliczeniach, zadaniach, dokumentach, pamięci, źródłach i datach. Napisz np. „policz: 2+2”, „zapamiętaj: termin = 5 listopada” lub „przypomnij: termin”.')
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
     return self.teacher_lookup(text,data,session)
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
   result=handle(text,language=data.get('response_language'))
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
