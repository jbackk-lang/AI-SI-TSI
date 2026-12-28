"""Session-scoped topic navigation, explicit corrections and source references."""
import re
from dialogue_service import fold,STOP,sentences

TIME=re.compile(r'(?<!\d)(?:[01]?\d|2[0-3]):[0-5]\d(?!\d)')

def concept_words(app,text):
 auxiliaries=set('być byc będzie bedzie będą beda był byl była byla było bylo były byly be will is are was were'.split())
 words=set(re.findall(r'[^\W\d_]+',text.casefold()))-STOP-auxiliaries
 result=set()
 for word in words:
  if len(word)>2:
   entries=getattr(app.evidence_gate.lexicon,'entries',lambda w:[])(word)
   if entries and all(r.get('pos') in ('verb','conj','prep','pron','particle','num') for r in entries):continue
   result.update(app.evidence_gate.lexicon.lemmas(word))
 return result

def before(app,text,data,session):
 raw=text.strip();en=data.get('response_language')=='en';state=app.dialogue.state(session) or {}
 # Source metadata is not a definition or an invitation to fetch another page.
 reference=re.fullmatch(r'(?is)(?:skąd wiesz(?: o)?|skad wiesz(?: o)?|podaj źródło(?: o)?|podaj zrodlo(?: o)?|what is your source(?: for)?|where did you find(?: information about)?)\s*(.*?)\s*[?.!]?\s*',raw)
 if re.fullmatch(r'(?is)(?:a\s+)?(?:skąd masz (?:tę|tą|te|ta) informacj[ęe]|skad masz (?:te|ta) informacje|skąd to wiesz|skad to wiesz|jakie jest (?:twoje )?źródło|where (?:did|do) you (?:get|find) (?:this|that)(?: information)?|what is (?:the |your )?source(?: of (?:this|that))?)\s*[?.!]*',raw):
  history=app.store.history(session)
  if history:
   previous=history[-1]['response'];refs=list(previous.get('sources') or [])
   lexical=previous.get('lexical_understanding',{});source=lexical.get('source')
   if source:refs.append(dict(url=source,title=lexical.get('meaning',{}).get('word') or lexical.get('word',''),kind='local_dictionary'))
   if refs:
    return dict(status='source_reference',answer=('Source of my previous answer:\n' if en else 'Źródło mojej poprzedniej odpowiedzi:\n')+'\n'.join(s.get('title','')+' — '+s.get('url','') for s in refs),sources=refs,teacher_route=True)
   return dict(status='source_reference',answer='The previous answer came from a local tool or rule; no external source was recorded.' if en else 'Poprzednia odpowiedź pochodzi z lokalnego narzędzia lub reguły; nie zapisano dla niej zewnętrznego źródła.',sources=[],teacher_route=True)
  return dict(status='needs_clarification',answer='Which answer do you mean?' if en else 'O którą odpowiedź pytasz?',missing=['previous_answer'],teacher_route=True)
 if reference:
  from context_memory import memory
  query=concept_words(app,reference[1]);sources=memory(app,session).entries(('web_source','dictionary_source','user_note'))
  ranked=[]
  for source in sources:
   content=source.get('name','')+' '+source.get('origin','')+' '+' '.join(p for _,p in source.get('paragraphs',[]))
   score=len(query&concept_words(app,content[:2000]))
   if not query or score:ranked.append((score,source))
  if ranked:
   best=max(score for score,_ in ranked);chosen=[s for score,s in ranked if score==best][-3:]
   refs=[dict(title=s.get('name',''),url=s.get('origin',''),kind=s.get('kind'),authority=s.get('authority','')) for s in chosen]
   return dict(status='source_reference',answer=('Sources:\n' if en else 'Źródła:\n')+'\n'.join(s['title']+(' — '+s['url'] if s['url'] else '') for s in refs),sources=refs,answer_language='en' if en else 'pl',teacher_route=True)
  return dict(status='needs_clarification',answer='I have no saved source for this topic.' if en else 'Nie mam w tej rozmowie zapisanego źródła dla tego tematu.',answer_language='en' if en else 'pl',teacher_route=True)
 from answer_roles import conversation_followup
 followup=conversation_followup(app,raw,data,session,en,state)
 if followup is not None:return followup
 resume=re.fullmatch(r'(?is)(?:wróć|wroc|wróćmy|wrocmy|return|go back)\s+(?:do|to)\s+(?:(?:tekstu|tematu|rozmowy|the text|the topic)\s+)?(?:o\s+|about\s+)?(.+?)\s*[.!]?\s*',raw)
 if resume:
  from context_memory import memory
  query=concept_words(app,resume[1]);rows=[]
  for source in memory(app,session).entries(('conversation_text',)):
   body='\n'.join(p for _,p in source.get('paragraphs',[]));score=len(query&concept_words(app,body))
   if score:rows.append((score,source,body))
  if rows:
   best=max(r[0] for r in rows);chosen=[r for r in rows if r[0]==best]
   if len(chosen)==1:
    _,source,body=chosen[0];restored=dict(intent='context',text=body,source_text=body,output=body,missing=[],language='en' if en else 'pl',source_context_id=source['id'])
    app.dialogue.state(session,restored)
    return app.dialogue.result(restored,('Back to the earlier text:\n' if en else 'Wracam do wcześniejszego tekstu:\n')+body,intent='resume_context')
  return dict(status='needs_clarification',answer='Which earlier text do you mean? Provide a fragment.' if en else 'Do którego wcześniejszego tekstu mam wrócić? Podaj charakterystyczny fragment.',answer_language='en' if en else 'pl',teacher_route=True)
 correction=re.match(r'(?is)^(?:nie\s*[,—-]|poprawka\s*:|sprostowanie\s*:|correction\s*:|actually\s*,)\s*(.+)',raw)
 if correction and (state.get('source_text') or state.get('text')):
  given=correction[1];new=list(TIME.finditer(given));current=state.get('source_text') or state['text']
  if len(new)==1:
   clues=concept_words(app,TIME.sub('',given));options=[]
   for sentence in sentences(current):
    old=list(TIME.finditer(sentence));score=len(clues&concept_words(app,TIME.sub('',sentence)))
    if len(old)==1 and score:options.append((sentence,old[0]))
   if len(options)==1:
    sentence,old=options[0];revised=sentence[:old.start()]+new[0][0]+sentence[old.end():];body=current.replace(sentence,revised,1)
    previous=dict(state);previous.pop('previous',None);updated=dict(state,text=body,source_text=body,output=body,previous=previous,last_change=('Updated the time in the matching statement.' if en else 'Zaktualizowałem godzinę w pasującym zdaniu.'))
    return app.dialogue.save(session,updated,body,intent='revise')
   return dict(status='needs_clarification',answer='Which event should receive the new time? Point to its sentence.' if en else 'Którego zdarzenia dotyczy nowa godzina? Wskaż zdanie do zmiany.',answer_language='en' if en else 'pl',teacher_route=True)
 return None
