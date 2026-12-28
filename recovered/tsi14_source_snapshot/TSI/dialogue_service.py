"""Local semantic dialogue state and content-preserving text operations."""
import re,unicodedata,json
from collections import Counter

def fold(s):return ''.join(c for c in unicodedata.normalize('NFKD',s.casefold().replace('ł','l')) if not unicodedata.combining(c))
def is_reset(s):return bool(re.fullmatch(r'(?:zacznijmy od nowa|nowy temat|wyczysc kontekst rozmowy)[.! ]*',fold(s)))

def clean(s):return s.strip().strip('„”"').strip()
def sentences(s):
 from sentence_boundaries import split_sentences
 return split_sentences(s)
def words(s):return re.findall(r'[^\W\d_]+',fold(s))
STOP=set('a i w na z ze do o od po pod nad jest sa to ten ta te sie oraz lub nie jak co ale dla przy przez ma mam mnie prosze'.split())

def summarize(text,limit=2):
 parts=sentences(text)
 if len(parts)<=limit:return text
 freq=Counter(w for w in words(text) if w not in STOP and len(w)>2)
 # Preserve original wording and source order, including qualifications and negation.
 ranked=sorted(range(len(parts)),key=lambda i:sum(freq[w] for w in set(words(parts[i])))/max(1,len(words(parts[i])))**.5,reverse=True)[:limit]
 return ' '.join(parts[i] for i in sorted(ranked))

class DialogueService:
 def __init__(self,app):
  self.app=app
  from meaning_solver import MeaningSolver
  self.meaning=MeaningSolver(self.app.language.morphology())
  from sentence_composer import SentenceComposer
  self.composer=SentenceComposer(self.app.root,self.meaning)
 def state(self,session,value=None):
  state=self.app.store.state(session,'dialogue_v1',value)
  if value is None and state and not state.get('source_context_id') and (state.get('source_text') or state.get('text')):
   # Attach a reference for pre-existing sessions before revision/undo.
   import hashlib
   from context_memory import memory
   sha=hashlib.sha256((state.get('source_text') or state['text']).encode()).hexdigest()
   previous=next((row for row in memory(self.app,session).entries(('conversation_text',)) if row.get('sha256')==sha),None)
   if previous is not None:state['source_context_id']=previous['id']
  return state
 def result(self,state,answer,intent=None,status='conversation_result'):
  return dict(status=status,answer=answer,dialogue=dict(intent=intent or state.get('intent'),topic=state.get('topic',''),recipient=state.get('recipient',''),missing=state.get('missing',[]),method='local_semantic_dialogue_v1'))
 def save(self,session,state,answer,**kw):
  if state.get('text'):state['meaning_matrix']=self.meaning.analyze(state.get('source_text') or state['text'])
  if state.get('source_text') or state.get('text'):
   from context_memory import memory
   state['source_context_id']=memory(self.app,session).conversation_text(state.get('source_text') or state['text'],identifier=state.get('source_context_id'))
  self.state(session,state);result=self.result(state,answer,**kw)
  if state.get('meaning_matrix'):result['meaning_matrix']=state['meaning_matrix']
  return result
 def render(self,state):
  text=state['text'];intent=state['intent']
  if intent=='context':return ('I have read the text. You can ask a question about it.' if state.get('language')=='en' else 'Przeczytałem tekst. Możesz o niego zapytać albo poprosić o skrót lub zmianę.')
  if intent=='summary':return summarize(text,state.get('limit',2))
  if intent in ('list','plan'):
   parts=[re.sub(r'^\s*(?:[-*•]|\d+[.)])\s*','',x).strip() for x in re.split(r'\n+|\s*;\s*',text) if x.strip()]
   if len(parts)==1:parts=sentences(text)
   return '\n'.join((str(i)+'. ' if intent=='plan' else '• ')+x for i,x in enumerate(parts,1))
  if intent=='message':
   tone=state.get('tone','neutral');opening='Dzień dobry,' if tone=='formal' else ('Cześć,' if tone=='informal' else '')
   ending='Z poważaniem' if tone=='formal' else ''
   return '\n\n'.join(x for x in (opening,text,ending) if x)
  return text
 def handle(self,text,session):
  raw=text.strip();t=fold(raw);state=self.state(session) or {};pending=state.get('missing',[])
  from conversation_intents import acts,PL
  conversation_acts=acts(raw)
  if conversation_acts is not None:
   return self.result(state,'\n'.join(PL[k] for k in conversation_acts),intent='conversation_acts',status='needs_clarification' if any(k in ('wat','clarify') for k in conversation_acts) else 'conversation_result')|{'conversation_acts':conversation_acts}
  if not state.get('text') and re.match(r'(?i)^does\s+\w+\s+have\b',raw):
   return self.result(state,'I need a source text first. Start with Read: followed by the text.',intent='transformer_context',status='needs_clarification')
  causal=re.fullmatch(r'(?is)(?:macierz przyczynowa|macierz przyczynowo-kontekstowa|macierz kontekstowo-przyczynowa|zbuduj macierz przyczynową|zbuduj macierz przyczynowa|pokaż macierz przyczynową|pokaz macierz przyczynowa)(?::\s*(.*))?[.!? ]*',raw)
  if causal:
   source=(causal[1].strip() if causal[1] else '') or state.get('source_text') or state.get('text','')
   if not source:return self.result(state,'Podaj treść po „Macierz przyczynowa:”. Zależności zapisuj np. „A powoduje B”, „Jeśli A, to B” lub „Najpierw A, potem B”.',intent='context_causal',status='needs_clarification')
   from context_causal import analyze
   result=analyze(self.app,self.meaning,source)
   if causal[1]:
    state={'intent':'context','text':source,'source_text':source,'missing':[]};self.state(session,state)
   return self.result(state,result['answer'],intent='context_causal',status=result['status'])|result
  linking=re.fullmatch(r'(?is)(?:połącz informacje|polacz informacje|połącz zdania|polacz zdania)(?::\s*(.+))?[.!? ]*',raw)
  if linking or re.fullmatch(r'jak lacza sie (?:te )?(?:informacje|zdania)[?! .]*',t):
   source=(linking[1].strip() if linking and linking[1] else '') or state.get('source_text') or state.get('text','')
   if not source:return self.result(state,'Wklej 2–8 zdań po „Połącz informacje:” albo najpierw podaj tekst przez „Przeczytaj:”.',intent='vector_links',status='needs_clarification')
   from vector_language import connect
   result=connect(self.app,self.meaning,source)
   if linking and linking[1]:
    state={'intent':'context','text':source,'source_text':source,'missing':[]};self.state(session,state)
   return self.result(state,result['answer'],intent='vector_links',status=result['status'])|result
  if re.fullmatch(r'(?:pokaz macierze regul|pokaz matryce regul)[.!? ]*',t):
   matrices=self.app.language.morphology().grammar.report()
   answer='Macierz czasownik–przypadek: '+str(len(matrices['verbs']))+' × 7.\nMacierz przyimek–przypadek: '+str(len(matrices['prepositions']))+' × 7.\nMacierz zmiany wymagania przy przeczeniu: 7 × 7.\nMacierz część mowy–rola: '+str(len(matrices['parts']))+' × '+str(len(matrices['role_columns']))+'.\nUzgodnienie: iloczyny wektorów przypadku, liczby i rodzaju. Pełne wartości są w danych i szczegółach.'
   return self.result(state,answer,intent='grammar_matrices')|{'grammar_matrices':matrices}
  command=re.fullmatch(r'(?is)(odmień|odmien|analizuj odmianę|analizuj odmiane|sprawdź zapis|sprawdz zapis|sprawdź zdanie|sprawdz zdanie):\s*(.+)',raw)
  if command:
   kind=fold(command[1]);body=command[2].strip();morph=self.app.language.morphology()
   if kind.startswith('odmien'):
    if not re.fullmatch(r'[^\W\d_]+',body,re.UNICODE):return self.result(state,'Podaj jedno hasło słownikowe, np. „odmień: książka”.',intent='inflection',status='needs_clarification')
    from polish_matrices import describe_tag
    forms=morph.generate(body);answer='\n'.join(row['form']+' — '+describe_tag(row['tag']) for row in forms) if forms else 'Nie znalazłem form dla tego hasła. Sprawdź hasło słownikowe i wielkość liter.'
    return self.result(state,answer,intent='inflection')|{'inflection':forms,'limit':400}
   if kind.startswith('analizuj'):
    from polish_matrices import describe_tag
    matrix=morph.matrix(body);lines=[]
    for token in matrix['tokens']:
     variants=list(dict.fromkeys(row['lemma']+' — '+(describe_tag(row['tag']) if row.get('tag') else row.get('pos','')) for row in token['analyses'] if row.get('known')))
     lines.append(token['text']+': '+('; '.join(variants) or 'brak rozpoznanej formy'))
    return self.result(state,'\n'.join(lines),intent='morphology')|{'morphology_matrix':matrix}
   from writing_rules import WritingRules
   check=WritingRules(morph).inspect(body);lines=[str(issue['line'])+':'+str(issue['column'])+' — '+issue['message']+((' Propozycja: '+issue['suggestion']) if issue.get('suggestion') else '') for issue in check['issues']]
   if not lines:lines=['Nie wykryłem problemów w zakresie sprawdzanych reguł zapisu.']
   if check['unknown_words']:lines.append('Formy nierozpoznane przez słownik (nie muszą być błędne): '+', '.join(row['word'] for row in check['unknown_words']))
   result=self.result(state,'\n'.join(lines),intent='writing_check')|{'writing_validation':check}
   if kind.endswith('zdanie'):
    matrix=self.meaning.analyze(body);result['meaning_matrix']=matrix
    result['answer']=('Przypadki i uzgodnienia potwierdzają rozpoznaną strukturę.' if matrix['complete'] and matrix['frames'] else 'Nie potwierdziłem poprawnej konstrukcji zdania: '+'; '.join(item['reason'] for item in matrix['unparsed']))+'\n'+result['answer']
   return result
  audit=re.fullmatch(r'(?is)sprawd[zź] znaczenie:\s*(?:źródło|zrodlo):\s*(.*?)\n(?:odpowiedź|odpowiedz|kandydat):\s*(.+)',raw)
  if audit:
   check=self.meaning.audit(audit[1],audit[2]);labels={'supported':'Odpowiedź zachowuje rozpoznane role i warunki źródła.','rejected':'Odpowiedź zmienia znaczenie lub dodaje informację bez potwierdzenia.','unresolved':'Nie mogę jeszcze potwierdzić zgodności całego tekstu.'}
   result=self.result(state,labels[check['state']],intent='meaning_audit',status='meaning_'+check['state'])|{'meaning_validation':check}
   if check['state']=='rejected':
    correction=self.composer.compose(audit[1]);result['sentence_generation']=correction
    if correction['status']=='generated':result['answer']+='\nWersja zgodna ze źródłem: '+correction['sentence'];result['suggested_correction']=correction['sentence']
   return result
  if state.get('text') and re.fullmatch(r'(?:pokaz zaleznosci|pokaz znaczenie|pokaz matryce znaczenia)[.!? ]*',t):
   matrix=self.meaning.analyze(state.get('source_text') or state['text']);lines=[]
   from meaning_solver import display
   for frame in matrix['frames']:
    surface_roles={row['role']:row['lemma'] for row in frame.get('case_assignments',[])}
    roles=[('Wykonawca',surface_roles.get('actor',frame['actor'])),('Czynność',frame.get('action_lemma') or frame['action']),('Obiekt',surface_roles.get('object',frame['object'])),('Odbiorca',surface_roles.get('recipient',frame['recipient'])),('Czas',frame['time']),('Miejsce',frame['location']),('Warunek',frame['condition'])]
    lines.append('; '.join(label+': '+display(value) for label,value in roles if value)+'; przeczenie: '+('tak' if frame['negated'] else 'nie')+'; tryb: '+{'actual':'opis czynności','mozliwosc':'możliwość','obowiazek':'obowiązek','zamiar':'zamiar','plan':'plan'}.get(frame['modal'],frame['modal'])+'; czas gramatyczny: '+{'present':'teraźniejszy','past':'przeszły','future':'przyszły'}.get(frame['tense'],frame['tense'])+'; aspekt: '+{'perf':'dokonany','imperf':'niedokonany'}.get(frame.get('aspect'),frame.get('aspect','nieustalony')))
   if matrix['unparsed']:lines.append('Nierozstrzygnięte fragmenty: '+'; '.join('„'+item['text']+'” — '+item['reason'] for item in matrix['unparsed']))
   if matrix['conflicts']:lines.append('Wykryto sprzeczne informacje: '+str(len(matrix['conflicts'])))
   return self.result(state,'\n'.join(lines) or 'Nie rozpoznano jeszcze zależności.',intent='meaning_matrix')|{'meaning_matrix':matrix}
  if re.match(r'^(?:pomoc|help|/help|/pomoc)(?:\s|$|[?!.])',t):return self.help(raw)
  # Explicit reset never deletes durable notes, files or other sessions.
  if is_reset(raw):
   from context_memory import memory
   memory(self.app,session).clear()
   self.app.store.state(session,'document_material_v1',{})
   self.app.store.facts(session,[]);self.app.store.state(session,'relation_graph',{});self.app.store.state(session,'symbolic_function_v1',{})
   return self.save(session,{},'Zaczynamy nowy temat. O czym chcesz porozmawiać?',intent='reset')
  if re.fullmatch(r'(?:cofnij|cofnij ostatnia zmiane|przywroc poprzednia wersje)[.! ]*',t):
   old=state.get('previous')
   if not old:return self.result(state,'Nie mam wcześniejszej wersji tekstu do przywrócenia.',intent='undo')
   return self.save(session,old,old.get('output',''),intent='undo')
  if re.fullmatch(r'(?:czesc|hej|witaj|dzien dobry|hello)[!. ]*',t):return self.result(state,'Cześć! W czym mogę pomóc?',intent='greeting',status='ready')
  if re.fullmatch(r'(?:dzieki|dziekuje|dziekuje za pomoc)[!. ]*',t):return self.result(state,'Proszę. Możemy kontynuować albo zacząć nowy temat.',intent='acknowledge')
  if re.fullmatch(r'(?:co umiesz|co potrafisz|jak mozesz pomoc|pomoc)[?! .]*',t):
   return self.result(state,'Pomagam opracować podany tekst: streścić go, ułożyć w punkty, przygotować wiadomość i poprawiać kolejne wersje. Mogę zapisywać i odnajdywać notatki oraz korzystać z dokumentów, dat i narzędzi matematycznych. Napisz, co chcesz uzyskać; jeśli zabraknie treści, dopytam.',intent='capabilities')
  if re.fullmatch(r'(?:dlaczego|dlaczego tak|co zmieniles|wyjasnij zmiany)[?! .]*',t) and state.get('output'):
   method={'summary':'Wybrałem zdania z podanego tekstu na podstawie powtarzających się tematów. Zachowałem ich brzmienie i kolejność. To skrót, więc nie obejmuje wszystkich szczegółów.','list':'Rozdzieliłem podaną treść na punkty, zachowując jej kolejność.','plan':'Ułożyłem podane zadania w numerowaną listę. Nie ustalałem terminów ani zależności, których nie podano.','message':'Użyłem podanej treści i wybranego tonu wiadomości. Nie dopisywałem dat, nazwisk ani zobowiązań.'}
   return self.result(state,state.get('last_change') or method.get(state.get('intent'),'Zastosowałem wskazaną zmianę do ostatniej wersji tekstu.'),intent='explain')
  m=re.fullmatch(r'(?is)(?:zapamiętaj|zapamietaj),?\s+że\s+(.+)',raw)
  if m:
   body=m[1].strip();key=self.app.store.add('user_note',body[:80],body,{'status':'user_provided','origin':'dialogue'})
   return self.result(state,'Zapamiętałem: '+body,intent='remember')|{'id':key}
  m=re.fullmatch(r'(?is)(?:co pamiętasz o|co pamietasz o|przypomnij mi|kiedy mam|jaki jest mój|jaki jest moj|jakie mam)\s+(.+?)[?!.]*',raw)
  if m:
   query=m[1];terms=(set(words(query))|{word for lemma in self.app.language.lemmas(query) for word in words(lemma)})-STOP
   rows=self.app.store.search(query+' '+' '.join(self.app.language.lemmas(query)))
   rows=[r for r in rows if r['kind']=='user_note' and terms.intersection(words(r['title']+' '+r['body']))]
   answer='\n'.join((r['body'] if r['title']==r['body'] else r['title']+': '+r['body']) for r in rows) if rows else 'Nie mam zapisanej notatki na ten temat. Co chcesz zapamiętać?'
   return self.result(state,answer,intent='recall')|{'records':rows}
  if state.get('text') and (re.fullmatch(r'(?is)czy\s+\w+\s+ma\s+\w+\s*\?',raw) or re.match(r'(?i)^(?:does|who has|kto ma)\b',raw) or (state.get('language')=='en' and raw.endswith('?'))):
   from context_reader_service import TransformerContextService
   if not hasattr(self,'context_transformer'):self.context_transformer=TransformerContextService(self.app.root,self.meaning)
   source=state.get('source_text') or state['text']
   context=self.context_transformer.answer(source,raw)
   if context is None and (re.match(r'(?i)^does\b',raw) or (state.get('language')=='en' and not re.match(r'(?i)^czy\b',raw))):
    from english_context import clarification
    return self.result(state,clarification(source,raw),intent='transformer_context',status='needs_clarification')
   if context is not None:
    evidence=[sentence for sentence in sentences(source)]
    answer=context['answer']+'\n'+'\n'.join('„'+sentence+'”' for sentence in evidence)
    return self.result(state,answer,intent='transformer_context',status='needs_clarification' if context['state']=='U' else 'conversation_result')|{'context_transformer':context,'evidence':evidence,'source':'user_text'}
  if state.get('text') and re.match(r'^(?:kto|komu|czemu|kogo|czego|czym|co|kiedy|gdzie|jak|jaki|jaka|jakie|czy|ile|dlaczego)\b',t) and raw.endswith('?') and not re.match(r'^(?:czy mozesz|jak mozesz|co umiesz)\b',t):
   checked=self.meaning.answer(state.get('source_text') or state['text'],raw)
   if checked is not None:
    result=self.result(state,checked['answer'],intent='meaning_question',status='needs_clarification' if checked['state'] in ('unknown','conditional','conflict','needs_context','unresolved') else 'conversation_result')|{'meaning_validation':checked,'evidence':checked.get('evidence',[]),'source':'user_text'}
    if checked['state']=='supported':
     generated=[self.composer.compose(source) for source in dict.fromkeys(checked.get('evidence',[]))][:3]
     full=list(dict.fromkeys(row['sentence'] for row in generated if row['status']=='generated'))
     result['sentence_generation']=generated
     if full:
      lines=result['answer'].split('\n');result['answer']='\n'.join(lines[:1]+full+lines[1:]);result['full_sentences']=full
    return result
   ignored=STOP|set('kto kiedy gdzie jaki jaka jakie czy ile dlaczego tekst tekscie podanym podanego'.split())
   query=set(words(raw))-ignored
   lemmas=set(self.app.language.lemmas(raw))
   query.update(w for item in lemmas for w in words(item) if w not in ignored)
   source=state.get('source_text') or state['text'];ranked=[]
   for sentence in sentences(source):
    terms=set(words(sentence));overlap=query & terms
    if overlap:ranked.append((len(overlap),sentence))
   if ranked:
    best=max(score for score,_ in ranked);selected=[sentence for score,sentence in ranked if score==best][:3]
    from tsi_teacher.web_search import query_text
    audit=self.app.evidence_gate.assess(self.app.evidence_gate.frame(raw,query_text(raw)),'\n'.join(selected),source='user_text')
    if audit['decision']!='accept':
     en=state.get('language')=='en'
     labels={'time':('daty lub godziny','a date or time'),'location':('miejsca','a location'),'quantity':('wartości liczbowej','a numerical value'),'reason':('wyjaśnienia przyczyny','a causal explanation'),'explanatory_content':('wyjaśnienia','an explanation'),'source_content':('treści źródła','source content')}
     slots=[slot for slot in audit['missing_slots'] if slot not in ('source_content','explanatory_content')] or audit['missing_slots']
     missing=', '.join(labels.get(slot,('wymaganej informacji','the requested information'))[en] for slot in slots)
     answer='W podanym tekście brakuje '+missing+'. Podaj tę informację.' if missing else 'Podany fragment nie zawiera odpowiedzi na to pytanie. Podaj dodatkową informację.'
     if en:answer='The supplied text lacks '+missing+'. Please provide that information.' if missing else 'The supplied passage does not answer this question. Please provide more information.'
     return self.result(state,answer,intent='grounded_question',status='needs_clarification')|{'evidence_gate':audit,'source':'user_text','evidence':[]}
    return self.result(state,'W podanym tekście:\n'+'\n'.join('„'+v+'”' for v in selected),intent='grounded_question')|{'evidence':selected,'source':'user_text'}
   return self.result(state,'Nie znajduję w podanym tekście fragmentu odpowiadającego na to pytanie. Wskaż, o który fragment chodzi, albo podaj dodatkowe informacje.',intent='grounded_question',status='needs_clarification')
  # Revision acts only on this session's active text.
  change=re.fullmatch(r'(?is)(?:zamień|zamien|zmień|zmien)\s+[„"]?(.+?)[”"]?\s+na\s+[„"]?(.+?)[”"]?[.!]?',raw)
  operation=None
  if re.fullmatch(r'(?:skroc|skroc to|krocej|napisz krocej)[.! ]*',t):operation='summary'
  elif re.fullmatch(r'(?:w punktach|ujmij to w punkty|zamien na punkty|zrob liste)[.! ]*',t):operation='list'
  elif re.fullmatch(r'(?:bardziej formalnie|napisz formalnie|formalnie)[.! ]*',t):operation='formal'
  elif re.fullmatch(r'(?:mniej formalnie|nieformalnie|napisz nieformalnie)[.! ]*',t):operation='informal'
  if change or operation:
   if not state.get('output'):return self.result(state,'Podaj tekst, który mam zmienić.',intent='revise',status='needs_clarification')
   old=dict(state);old.pop('previous',None);state=dict(state,previous=old)
   if change:
    source,target=clean(change[1]),clean(change[2]);current=(state.get('source_text') or state['text']) if state.get('intent')=='context' else state['output']
    if source not in current:return self.result(old,'Nie znajduję w ostatnim tekście fragmentu „'+source+'”. Podaj dokładny fragment do zmiany.',intent='revise',status='needs_clarification')
    state['output']=current.replace(source,target);state['text']=state['text'].replace(source,target) if source in state['text'] else state['output'];state['tone']=state.get('tone','neutral') if source in old['text'] else 'neutral';state['source_text']=state.get('source_text',current).replace(source,target);state['last_change']='W ostatniej wersji zamieniłem fragment „'+source+'” na „'+target+'”.'
   elif operation in ('formal','informal'):
    if state.get('intent')!='message':return self.result(old,'Czy mam przygotować z tego wiadomość? Podaj odbiorcę i treść, którą chcesz przekazać.',intent='revise',status='needs_clarification')
    state['tone']=operation;state['output']=self.render(state);state['last_change']='Zmieniłem powitanie i zakończenie wiadomości. Treść pozostawiłem bez zmian.'
   else:
    state['text']=state['output'];state['intent']=operation;state['output']=self.render(state);state.pop('last_change',None)
   return self.save(session,state,state['output'])
  # Parse the command separately from arbitrary user-supplied content.
  header,sep,payload=raw.partition(':');h=fold(header)
  forms={'napisac':'napisz','przygotowac':'przygotuj','zredagowac':'zredaguj','strescic':'stresc','podsumowac':'podsumuj','ulozyc':'uloz','zrobic':'zrob','wypisac':'wypisz','przedstawic':'przedstaw','zapisac':'zapisz'}
  h=' '.join(forms.get(w,w) for w in h.split())
  h=h.rstrip('?!.')
  intent=None
  if re.match(r'^(?:przeczytaj|zapoznaj sie z tekstem|tekst do rozmowy)\b',h) or re.fullmatch(r'(?:read|read this|read this text|text for discussion)',h):intent='context'
  elif re.match(r'^(?:(?:prosze|czy mozesz)\s+)?(?:stresc|podsumuj|zrob streszczenie)\b',h):intent='summary'
  elif re.match(r'^(?:(?:prosze|czy mozesz)\s+)?(?:uloz|przygotuj|zrob|napisz)\s+(?:mi\s+)?(?:plan|liste zadan)\b',h):intent='plan'
  elif re.match(r'^(?:(?:prosze|czy mozesz)\s+)?(?:wypisz|uloz|przedstaw|zapisz)\s+.*(?:punkty|punktach|liste)\b',h):intent='list'
  elif re.match(r'^(?:(?:prosze|czy mozesz)\s+)?(?:napisz|przygotuj|zredaguj)\s+(?:mi\s+)?(?:wiadomosc|mail|e-mail|list|podziekowanie|prosbe)\b',h):intent='message'
  if intent:
   recipient='';m=re.search(r'(?i)\bdo\s+(.+)',header)
   if m:recipient=m[1].strip().rstrip('?!.')
   state={'intent':intent,'topic':header,'recipient':recipient,'text':payload.strip() if sep else '', 'tone':'formal' if 'formaln' in h and 'nieformaln' not in h else 'neutral','missing':[]}
   state['language']='en' if intent=='context' and re.fullmatch(r'(?:read|read this|read this text|text for discussion)',h) else 'pl'
   if not state['text']:
    state['missing']=['text'];question='Co chcesz przekazać w wiadomości? Podaj treść; możesz też wskazać odbiorcę.' if intent=='message' else ('Jakie zadania mam ułożyć w plan? Wymień je, rozdzielając średnikami.' if intent=='plan' else 'Wklej tekst, który mam opracować.')
    if state.get('language')=='en':question='Paste the text you want me to read.'
    return self.save(session,state,question,status='needs_clarification')
   state['source_text']=state['text'];state['output']=self.render(state);return self.save(session,state,state['output'])
  if pending==['text']:
   # A new explicit command must not be swallowed as the pending document.
   if re.match(r'^(?:policz:|oblicz:|fakty:|zapami[eę]taj:|przypomnij:|zadanie:)',raw,re.I):return None
   if raw.endswith('?') and len(raw.split())<8:return self.result(state,'Czekam na treść do poprzedniego polecenia. Wklej ją albo napisz „nowy temat”.',status='needs_clarification')
   state=dict(state,text=raw,missing=[]);state['source_text']=state['text'];state['output']=self.render(state);return self.save(session,state,state['output'])
  return None
 def unhandled(self,text):
  t=fold(text)
  from case_frame_parser import QUESTION_ROLES
  first=words(text)[:1]
  slot=QUESTION_ROLES.get(first[0]) if first else None
  if slot:
   labels={'time':'terminu','location':'miejsca','actor':'osoby wykonującej czynność','recipient':'odbiorcy','object':'obiektu'}
   answer='Nie mam źródła pozwalającego na ustalenie '+labels[slot]+'. Podaj, czego dotyczy pytanie, i wklej odpowiedni tekst przez „Przeczytaj: …”.'
   return self.result({},answer,intent='missing_evidence',status='needs_clarification')|{'request_matrix':{'requested_role':slot,'missing':['source_text'],'evidence_state':'missing'}}
  if re.match(r'^(?:wyjasnij|wytlumacz|opisz)\s+',t):
   return self.result({},'Nie mam jeszcze podstaw, by samodzielnie wyjaśnić ten temat. Wklej materiał przez „Przeczytaj: …”; mogę znaleźć odnoszące się do pytania fragmenty i przygotować skrót.',intent='explain_topic',status='needs_clarification')
  if re.match(r'^(?:napisz|stworz|opowiedz|wymysl)\b',t):
   return self.result({},'Nie potrafię jeszcze samodzielnie stworzyć takiej wypowiedzi. Mogę opracować podany szkic: skrócić go, ułożyć w punkty lub wprowadzić wskazane poprawki.',intent='compose',status='needs_clarification')
  return self.result({},'Nie mam jeszcze odpowiedniego sposobu wykonania tej prośby. Mogę opracować podany tekst, przygotować wiadomość, uporządkować zadania lub wyszukać notatkę. Do pracy z tekstem użyj np. „Przeczytaj: …” lub „Streść: …”.',intent='unsupported',status='needs_clarification')

 def help(self,text='pomoc'):
  data=json.loads((self.app.root/'data/help.json').read_text(encoding='utf-8'))
  query=fold(re.sub(r'^/?(?:pomoc|help)[\s:]*','',text,flags=re.I)).strip('?! .')
  sections=[section for section in data['sections'] if not query or query in fold(section['id']+' '+section['title'])]
  if not sections:return self.result({},'Działy pomocy: '+', '.join(s['id'] for s in data['sections'])+'. Wpisz np. „pomoc tekst”.',intent='help')
  lines=[data['title'],data['intro'],data['keyboard']]
  for section in sections:
   lines+=['',section['title']]
   if section.get('note'):lines.append(section['note'])
   lines += ['• '+item['example'] for item in section['items']]
  return self.result({},'\n'.join(lines),intent='help')


