"""API boundary for the meaning graph and new-word shelf. No weight training."""
from new_word_buffer import NewWordBuffer
import re,json
from contextlib import closing
class LexiconService:
 def __init__(self,app):
  self.app=app;self.buffer=NewWordBuffer(app.root,path=app.store.path.parent/'new_words.sqlite')
 def course_definitions(self):
  if not hasattr(self,'_course_definitions'):
   path=self.app.root/'data/definicje-tsi.json'
   self._course_definitions=json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
  return self._course_definitions
 def _topic(self,session):return (self.app.store.state(session,'incubator_context_v1') or {}).get('topic','general')
 def _reply(self,word,meaning,status='lexical_definition'):
  source=meaning.get('source','user_definition')
  return dict(status=status,answer='; '.join(meaning.get('glosses',[])),answer_language='pl',
   lexical_understanding=dict(word=word,source=source,meaning=meaning,weights_changed=False,scope='word_meaning_not_world_fact'))
 def before_route(self,text,data,session,profile):
  if data.get('lesson_id') and data.get('mode','auto')=='auto':
   from topic_lessons import TopicLessons
   if data.get('response_language','pl')!='pl':return dict(status='needs_clarification',answer='Lesson questions currently support Polish. Please ask in Polish.',answer_language='en',lexical_understanding=dict(state='U',weights_changed=False))
   result=TopicLessons(self.buffer).ask(profile,data['lesson_id'],text,self.app.language.morphology())
   result['lexical_understanding']=dict(scope='selected_lesson_only',weights_changed=False)
   return result
  if data.get('mode','auto')!='auto' or data.get('response_language','pl')!='pl' or data.get('use_material'):return None
  from dialogue_service import is_reset
  topic=self._topic(session);pending=self.app.store.state(session,'lexical_pending_v1') or {}
  if is_reset(text) or pending.get('profile')!=profile or pending.get('topic')!=topic:
   self.app.store.state(session,'lexical_pending_v1',{});pending={}
  correction=re.fullmatch(
   r'(?i)(?:(?:poprawka|sprostowanie)\s*:\s*|nie,\s*pomy[l\u0142]ka[.!]\s*|ta definicja jest niepoprawna[.!]\s*)'
   r'([^\W\d_]+)\s+(?:to|oznacza|znaczy)\s+([^?\n]{1,2000})',
   text.strip())
  if correction:
   word,definition=correction.groups()
   selected=self.buffer.selected_for(profile,word,topic)
   if selected and selected['meaning'].get('source')=='user_definition':
    self.buffer.define(profile,selected['id'],definition)
    updated=self.buffer.selected_for(profile,word,topic)
    self.app.store.state(session,'lexical_pending_v1',{})
    result=self._reply(word,updated['meaning'],'lexical_definition_saved')
    result['answer']='Zaktualizowa\u0142em Twoj\u0105 definicj\u0119 has\u0142a "'+word+'": '+definition
    return result
  if pending:
   if text.strip().casefold().strip('.!') in ('nie wiem','nie pamiętam','nie rozumiem'):
    self.app.store.state(session,'lexical_pending_v1',{})
    return dict(status='needs_clarification',answer='Pozostawiam znaczenie słowa „'+pending['word']+'” nierozstrzygnięte. Możesz wrócić do niego w schowku słów.',answer_language='pl',lexical_understanding=dict(word=pending['word'],state='U',weights_changed=False))
   if pending.get('candidates') and re.fullmatch(r'\s*\d{1,2}\s*[.!]?\s*',text):
    choice=int(re.search(r'\d+',text)[0])-1
    if not 0<=choice<len(pending['candidates']):return dict(status='needs_clarification',answer='Wybierz numer z podanej listy znaczeń.',answer_language='pl',lexical_understanding=dict(state='U'))
    chosen=pending['candidates'][choice];self.buffer.choose(profile,pending['id'],chosen['id']);self.app.store.state(session,'lexical_pending_v1',{})
    return self._reply(pending['word'],chosen,'lexical_meaning_selected')
   escaped=re.escape(pending['word']);match=re.fullmatch(r'(?is)\s*[„\"]?'+escaped+r'[”\"]?\s+(?:to|oznacza)\s+(.+?)\s*',text)
   if match is None:match=re.fullmatch(r'(?is)\s*(?:to|oznacza)\s+(.+?)\s*',text)
   if match and '?' not in text:
    definition=match[1].strip()
    if definition.casefold().startswith(('nie wiem','nie rozumiem')):return None
    self.buffer.define(profile,pending['id'],definition);selected=self.buffer.selected_for(profile,pending['word'],topic);self.app.store.state(session,'lexical_pending_v1',{})
    result=self._reply(pending['word'],selected['meaning'],'lexical_definition_saved');result['answer']='Zapisałem Twoje wyjaśnienie słowa „'+pending['word']+'”: '+definition;return result
  # Bounded definition-question grammar; it never supplies an answer to an
  # unrelated factual question merely because one word is in the dictionary.
  match=re.fullmatch(r'(?is)\s*(?:co oznacza|co znaczy|co to jest|czym jest|wyjaśnij(?: pojęcie)?|wyjasnij(?: pojecie)?|podaj definicję|podaj definicje)\s+(?:słowo\s+|imię\s+)?[„\"]?([^?\n]+?)[”\"]?\s*[?.!]?\s*',text)
  if not match:
   from dictionary_inquiry import DictionaryInquiry
   result=DictionaryInquiry(self.buffer.network,self.app.language.morphology()).find(text)
   if result:self.app.store.state(session,'lexical_pending_v1',{})
   return result
  word=match[1].strip().strip('„”\" .!');context=text
  selected=self.buffer.selected_for(profile,word,topic) if len(word)<=80 else None
  if selected:return self._reply(word,selected['meaning'])
  if len(word.split())>3:return None
  key=word.casefold()
  water_forms={'wody':'woda','wodę':'woda','wodą':'woda','wodzie':'woda'}
  # Resolve the form only when a question explicitly asks about a word.
  if re.match(r'(?i)^\s*(?:co oznacza|co znaczy)\s+słowo\s+',text):
   key=water_forms.get(key,key)
  definition=self.course_definitions().get(key)
  if definition:
   result=self._reply(word,dict(glosses=[definition],source='local_introductory_course'),'lexical_definition')
   if not hasattr(self,'_course_questions'):
    path=self.app.root/'data/pytania-o-wode.json'
    self._course_questions=json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
   question=self._course_questions.get(key)
   if question:result['follow_up_question']=question
   return result
  if len(word.split())>1 and not self.buffer.network.lookup(word):return None
  proposal=self.buffer.network.propose(word,context,self.app.language.morphology());candidates=proposal['candidates']
  if len(candidates)==1:return self._reply(word,candidates[0])
  identifier=self.buffer.add(profile,word,context,kind='name' if re.search(r'\bimię\b',text,re.I) else 'word',topic=topic)
  with closing(self.buffer.connect()) as db:stored=self.buffer._row(db,profile,identifier)
  candidates=json.loads(stored['candidates'])
  self.app.store.state(session,'lexical_pending_v1',dict(profile=profile,topic=topic,word=word,id=identifier,candidates=candidates[:12]))
  if candidates:
   answer='Słowo „'+word+'” ma kilka znaczeń. Które masz na myśli?\n'+'\n'.join(str(i+1)+'. '+'; '.join(row['glosses']) for i,row in enumerate(candidates[:12]))
  else:answer='Nie znam jeszcze znaczenia słowa „'+word+'” w tym kontekście. Napisz „'+word+' to …” albo sprawdź je w schowku słów.'
  result=dict(status='needs_clarification',answer=answer,answer_language='pl',lexical_understanding=dict(word=word,state='U',weights_changed=False,meaning_candidates=len(candidates)))
  if not candidates:result['word_clarification']=dict(unknown=[dict(word=word,id=identifier)],topic=topic,web_lookup_automatic=False,definition_lookup_first=True,weights_changed=False)
  return result
 def observe_unknown(self,text,data,session,profile,result):
  if result.get('lexical_understanding') or data.get('mode','auto')!='auto' or data.get('response_language','pl')!='pl' or data.get('use_material') or result.get('status')!='needs_clarification' or re.search(r'\d|https?://',text):return result
  if self.app.incubator().protected_result(result):return result
  focus=self.app.store.state(session,'incubator_context_v1') or {};topic=focus.get('topic','general');unknown=[]
  for word in dict.fromkeys(re.findall(r'[^\W\d_]{3,}',text,re.UNICODE)):
   if self.buffer.selected_for(profile,word,topic) or self.buffer.network.lookup(word):continue
   if any(row.get('known') for row in self.app.language.morphology().lookup(word)):continue
   identifier=self.buffer.add(profile,word,text,topic=topic);unknown.append(dict(word=word,id=identifier))
   if len(unknown)==3:break
  if not unknown:return result
  words=', '.join('„'+row['word']+'”' for row in unknown)
  if len(unknown)==1:self.app.store.state(session,'lexical_pending_v1',dict(profile=profile,topic=topic,word=unknown[0]['word'],id=unknown[0]['id'],candidates=[]))
  return dict(result,answer='Nie znam jeszcze znaczenia '+('słowa ' if len(unknown)==1 else 'słów ')+words+' w tym zdaniu. Co oznaczają? Wyjaśnienie możesz zapisać w schowku słów.',
   word_clarification=dict(unknown=unknown,topic=topic,web_lookup_automatic=False,definition_lookup_first=True,weights_changed=False))
 def manage(self,profile,data):
  if data.get('action','').startswith('lesson_'):
   from topic_lessons import TopicLessons
   lessons=TopicLessons(self.buffer);action=data['action']
   if action=='lesson_create':return lessons.create(profile,data.get('topic',''),data.get('text',''),data.get('url',''),data.get('focus_words'))
   if action=='lesson_get':return lessons.get(profile,data.get('id',''))
   if action=='lesson_list':return lessons.list(profile)
   if action=='lesson_ask':return lessons.ask(profile,data.get('id',''),data.get('question',''),self.app.language.morphology())
   raise ValueError('Nieznana czynność lekcji.')
  if data.get('action')=='lookup':
   result=self.buffer.network.propose(data.get('word',''),data.get('context',''),self.app.language.morphology())
   result['selected_in_topic']=self.buffer.selected_for(profile,data.get('word',''),data.get('topic','general'))
   return result
  result=self.buffer.manage(profile,data)
  manifest=self.app.root/'data/meaning_network/manifest.json'
  if manifest.exists():result['network']=json.loads(manifest.read_text(encoding='utf-8'))
  from integrated_math.mathematics_reference import index,normalize
  maths=index(self.app.root/'integrated_math')
  result['course_concepts']=len({normalize(term) for term in self.course_definitions()} | set(maths))
  return result
