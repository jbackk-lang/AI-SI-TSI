"""Resolve requested roles from conversation before selecting a solver or source."""
import re

VALUE_REQUEST=re.compile(
    r'(?i)(?:a |and )?(?:(?:ile )?(?P<verb>wynosi|wynoszą) |jaka jest wartość |'
    r'wyznacz |what is (?:the value of )?|find )(?P<variable>[xyz])\s*[?.!]*'
)

def equation_followup(app,text,data,session):
    if data.get('use_material') or data.get('files') or data.get('paths'):return None
    match=VALUE_REQUEST.fullmatch(text.strip())
    if not match:return None
    variable=match['variable'].lower()
    en=data.get('response_language')=='en'
    roles=dict(schema='tsi.answer-roles/1',goal='equation',unknown=variable)
    verb=match['verb']
    if verb:
        meanings=app.language.morphology().lookup(verb)
        roles['verb_lemma']=next((row['lemma'] for row in meanings if row.get('lemma')=='wynosić'),'wynosić')
        roles['verb_role']='value_requested'
    if variable!='x':
        answer='This equation solver supports x. Provide an equation in x.' if en else 'Ten solver równań obsługuje x. Podaj równanie z niewiadomą x.'
        return dict(status='needs_clarification',answer=answer,missing=['supported_variable'],math_roles=roles)

    from tsi_shared.pending_task import expression
    history=app.store.history(session)
    previous=history[-1]['response'] if history else {}
    plan=previous.get('planning',{})
    value=None
    if previous.get('verified') and plan.get('goals')==['equation']:
        value=plan.get('inputs',{}).get('expression')
        if value:roles['expression_source']='previous_verified_task'
    elif previous.get('dialogue',{}).get('intent')=='context':
        state=app.dialogue.state(session) or {}
        source=state.get('source_text') or state.get('text') or ''
        # Require a single explicitly labelled equation and keep additional conditions out
        # of this path until the solver can represent them as typed roles.
        if source.count('=')==1 and not re.search(r'(?i)[<>≤≥≠]|\b(?:pod warunkiem|dla x|całkowit\w*|dodatni\w*|ujemn\w*|dziedzin\w*|assuming|integers?|positive|negative|domain)\b',source):
            for line in re.split(r'[.!?](?=\s|$)|\n',source):
                labelled=re.search(r'(?i)\b(?:równanie|rownanie|equation)\s*(?:(?:to|jest|is)\s+)?[:„" ]*([^„”"]+)',line)
                if labelled and '=' in labelled[1]:
                    value=expression(labelled[1].strip())
                    if value:roles['expression_source']='pasted_text'
                    break
    if not isinstance(value,str) or not re.search(r'(?<![A-Za-z_])x(?![A-Za-z_])',value,re.I):
        answer='Which equation should I use to find x?' if en else 'Podaj równanie, z którego mam wyznaczyć x.'
        return dict(status='needs_clarification',answer=answer,missing=['equation'],math_roles=roles)
    roles['expression']=value
    from tsi_shared.tasks import TaskService
    if not hasattr(app,'_task_service'):app._task_service=TaskService(app.root,store=app.store)
    command=('Solve equation: ' if en else 'Rozwiąż równanie: ')+value
    result=app._task_service.reply(command,session=session,language='en' if en else 'pl')
    if result is None:
        answer='The equation could not be assigned to the solver.' if en else 'Nie udało się przypisać równania do solvera.'
        return dict(status='needs_clarification',answer=answer,missing=['valid_equation'],math_roles=roles)
    result['math_roles']=roles
    return result

SOURCE_FOLLOWUPS={
 'crew':r'kto (?:jeszcze )?(?:był|byl|leciał|lecial) w załodze|who (?:else )?was in the crew',
 'duration':r'ile (?:trwała|trwala|trwa) (?:ta )?misja|how long did the mission last',
 'product':r'co (?:wtedy |w tym procesie )?powstaje|what (?:does it produce|is produced)',
 'launch':r'kiedy (?:wystartowała|wystartowala)(?: (?:ta )?misja)?|when did (?:it|the mission) launch',
}

PRODUCT_EVIDENCE=re.compile(
 r'(?i)\b(?:powstaj(?:e|ą)|powsta(?:ł|ła|ło|ły)|rezultatem\s+[^.!?]{1,90}?\s+by(?:ł|ła|ło|ły)|'
 r'(?:was|were) produced|the result (?:was|is))\b'
)

def pasted_followup(app,raw,state,en):
 from dialogue_service import sentences
 question=re.sub(r'(?i)^(?:a|and)\s+','',raw).rstrip('?.! ')
 if not re.fullmatch(SOURCE_FOLLOWUPS['product'],question,re.I):return None
 source=state.get('source_text') or state.get('text')
 evidence=list(dict.fromkeys(line for line in sentences(source) if PRODUCT_EVIDENCE.search(line)))
 if len(evidence)==1:
  prefix='In the supplied text: ' if en else 'W podanym tekście: '
  return app.dialogue.result(state,prefix+'„'+evidence[0]+'”',intent='grounded_question')|dict(source='user_text',evidence=evidence)
 if evidence:
  answer='Which of the processes described do you mean?' if en else 'O który z opisanych procesów pytasz?'
 else:
  answer='The text does not state what is produced.' if en else 'W podanym tekście brakuje informacji o tym, co powstaje.'
 return app.dialogue.result(state,answer,intent='grounded_question',status='needs_clarification')|dict(source='user_text',evidence=[])

def source_followup(app,raw,data,session,en):
 question=re.sub(r'(?i)^(?:a|and)\s+','',raw).rstrip('?.! ')
 role=next((key for key,pattern in SOURCE_FOLLOWUPS.items() if re.fullmatch(pattern,question,re.I)),None)
 if not role:return None
 history=[]
 for entry in reversed(app.store.history(session)[-8:]):
  if entry['response'].get('dialogue',{}).get('intent')=='reset':break
  history.append(entry)
 previous=history[0]['response'] if history else {}
 from tsi_teacher.evidence_gate import numbered_subject
 sources=previous.get('sources',[])
 wiki=next((row for row in sources if row.get('kind')=='wiki_excerpt'),None)
 subject=numbered_subject(wiki.get('title','')) if wiki else ''
 topics=list(dict.fromkeys(numbered_subject(row['request'].get('text','')) for row in history))
 topics=[topic for topic in topics if topic]
 if role in ('crew','duration','launch') and len(topics)>1:
  prompt='Which mission do you mean: ' if en else 'O którą misję pytasz: '
  return dict(status='needs_clarification',answer=prompt+' czy '.join(topics[:3])+'?',missing=['mission'],teacher_route=True)
 lexical=previous.get('lexical_understanding',{})
 word=lexical.get('meaning',{}).get('word') or lexical.get('word','')
 if role=='product' and previous.get('status')=='lexical_definition' and re.fullmatch(r'[^\W\d_]{3,60}',word) and lexical.get('source') not in ('user_definition',''):
  wiki=dict(title=word,kind='wiki_excerpt')
 if (role=='product' and wiki) or (role!='product' and subject):
  from tsi_teacher.service import TeacherService
  if not hasattr(app,'_teacher_service'):app._teacher_service=TeacherService(app.root,gate=app.evidence_gate)
  if role=='crew':return app._teacher_service.crew_followup([wiki],en,bool(re.search(r'(?i)\b(jeszcze|else)\b',question)))
  if role=='launch':return app.teacher_lookup(('When did the mission launch, ' if en else 'Kiedy wystartowała misja ')+subject+'?',data,session)
  return app._teacher_service.fact_followup(wiki,role,en)
 prompt=('Which process do you mean?' if en else 'O który proces pytasz?') if role=='product' else ('Which mission do you mean?' if en else 'O którą misję pytasz?')
 return dict(status='needs_clarification',answer=prompt,missing=['process' if role=='product' else 'mission'],teacher_route=True)

def conversation_followup(app,raw,data,session,en,state):
 if not (data.get('use_material') or data.get('files') or data.get('paths')):
  if state.get('source_text') or state.get('text'):
   if state.get('intent')=='context':
    followup=pasted_followup(app,raw,state,en)
    if followup is not None:return followup
    question=re.match(r'(?i)^(?:a|and)\s+((?:kto|komu|co|kogo|czego|czym|gdzie|kiedy|ile|who|what|where|when|how)\b.+\?)$',raw)
    if question:
     grounded=app.dialogue.handle(question[1],session)
     if grounded is not None:
      from case_frame_parser import QUESTION_ROLES
      query=grounded.get('meaning_validation',{}).get('query') or {}
      requested=QUESTION_ROLES.get(question[1].split()[0].casefold())
      grounded['answer_roles']=dict(schema='tsi.answer-roles/1',goal='source_question',source='active_text',
                                   unknown=query.get('question_slot') or requested,subject=query.get('actor'),
                                   predicate=query.get('action_lemma'),object=query.get('object'))
      return grounded
  else:
   followup=source_followup(app,raw,data,session,en)
   if followup is not None:return followup
