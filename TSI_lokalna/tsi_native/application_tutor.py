"""Uniform, bounded explanation of the current tool request and selected field."""
import json,re,unicodedata

ENDPOINTS={'/api/academic':'academic','/api/story':'story','/api/run':'solve','/api/foundations':'foundations','/api/equation-analysis':'equation_study','/api/quantum-linear':'quantum_linear'}
def fold(text):return ''.join(c for c in unicodedata.normalize('NFKD',text.lower().replace('ł','l')) if not unicodedata.combining(c))
def present(value,limit=2500):
 if value is None:return ''
 if isinstance(value,(dict,list)):return json.dumps(value,ensure_ascii=False)[:limit]
 return str(value)[:limit]

def respond(service,context,text='',role='helper',intent=None,language='pl',hint_index=0,root=None):
 en=language=='en';t=lambda pl,english:english if en else pl
 if role not in ('helper','teacher','narrator'):raise ValueError('Nieznana rola asystenta.')
 if not isinstance(context,dict) or len(json.dumps(context))>20000:raise ValueError('Niepoprawny kontekst zadania.')
 endpoint=context.get('endpoint');request=context.get('request',{});focus=context.get('focus')
 if not isinstance(request,dict):raise ValueError('Niepoprawne dane zadania.')
 if intent is None:
  normalized=fold(text)
  intent='hint' if re.search(r'wskaz|podpow|hint|dalej|next',normalized) else 'reveal' if re.search(r'pokaz.*(?:wynik|rozwiaz)|show.*(?:result|solution)',normalized) else 'explain'
 if intent not in ('hint','next','explain','reveal','focus'):raise ValueError('Nieznany rodzaj pomocy.')
 if not isinstance(hint_index,int) or isinstance(hint_index,bool) or not 0<=hint_index<=100:raise ValueError('Niepoprawna wskazówka.')
 if focus and (intent=='focus' or intent=='explain'):
  if not isinstance(focus,dict):raise ValueError('Niepoprawny wybór wielkości.')
  label=present(focus.get('label'),160);value=present(focus.get('value'),300);unit=present(focus.get('unit'),60)
  answer=t('Wybrana wielkość: ','Selected quantity: ')+label
  if value:answer+='\n'+t('Aktualna wartość: ','Current value: ')+value+(' '+unit if unit else '')
  definitions={'a':t('Bok a jest oznaczeniem konkretnego boku; w trójkącie leży naprzeciw kąta α.','Side a denotes a particular side; in a triangle it is opposite angle α.'),'h':t('Wysokość jest odległością prostopadłą do wybranej podstawy.','Height is the perpendicular distance to the selected base.'),'r':t('Promień łączy środek z brzegiem; średnica ma długość 2r.','A radius connects the centre to the boundary; the diameter is 2r.'),'F':t('Siła jest wielkością wektorową. W tym modelu podajesz jej wartość w określonym kierunku.','Force is a vector. This model takes its magnitude in a specified direction.'),'A':t('Pole przekroju ma jednostkę długości do kwadratu.','Cross-sectional area has squared length units.'),'alpha':t('α oznacza wskazany kąt. Sprawdź, czy jest wewnętrzny, zewnętrzny, wierzchołkowy czy przy podstawie.','α denotes the selected angle. Check whether it is interior, exterior, apex or base.')} 
  symbol=focus.get('symbol');definition=definitions.get(symbol)
  if definition:answer+='\n'+definition
  else:answer+='\n'+t('To pole odnosi się do wskazanego elementu zadania. Sprawdź jego rolę i jednostkę przed podstawieniem do wzoru.','This field belongs to the selected part of the problem. Check its role and unit before substitution.')
  return {'status':'contextual_help','answer':answer,'answer_method':'selected_field_context','context_title':present(context.get('title'),160)}
 if endpoint=='/api/triangle':
  from triangle_course import run
  actual=run(dict(request,action='reveal',language=language))
 elif endpoint=='/api/teacher-task':
  from teacher_tasks import TeacherTasks
  row=next((r for r in TeacherTasks(root/'runtime/teacher_tasks.sqlite').list()['tasks'] if r['id']==request.get('id')),None)
  if not row:raise ValueError('Zadanie nie jest dostępne.')
  actual={'status':'ready','hints':row['hints'],'prompt':row['prompt']}
  if intent=='reveal':return {'status':'contextual_help','answer':t('Bank nauczyciela nie udostępnia tu wzorca rozwiązania. Użyj wskazówek albo sprawdzania odpowiedzi.','The teacher bank does not reveal its answer key here. Use hints or answer checking.')}
 elif endpoint in ENDPOINTS:
  from admin_auth import protected
  if protected(endpoint,request):raise ValueError('Kontekst asystenta nie może zmieniać ustawień nauki ani banku poprawek.')
  actual=service.run(ENDPOINTS[endpoint],request)
 else:
  return {'status':'needs_clarification','answer':t('Uruchom zadanie w wybranym dziale albo wskaż jego dane. Nie mam jeszcze aktualnego obliczenia do omówienia.','Run the exercise in its subject or select its givens. There is no current calculation to explain.')}
 if not isinstance(actual,dict):raise ValueError('Niepoprawna odpowiedź narzędzia.')
 title=present(context.get('title'),160)
 if intent in ('hint','next') or role=='teacher' and intent!='reveal':
  hints=actual.get('hints')
  if not isinstance(hints,list) or not hints:hints=[t('Oddziel dane od szukanej wielkości i sprawdź jednostki.','Separate the givens from the unknown and check the units.'),t('Zapisz zależność i warunki jej stosowania.','Write the relation and its assumptions.'),t('Wykonaj jeden krok; sprawdź go przed przejściem dalej.','Take one step and check it before continuing.')]
  hint=present(hints[hint_index%len(hints)])
  formula=actual.get('formula')
  if formula and hint_index>0:hint+='\n'+present(formula)
  return {'status':'contextual_help','answer':hint,'hint_count':len(hints),'context_title':title,'answer_method':'current_task_hint','tool_status':actual.get('status')}
 lines=[]
 if title:lines.append(title)
 for key,label in [('prompt',t('Treść','Problem')),('formula',t('Zależność','Relation')),('domain',t('Dziedzina','Domain')),('assumptions',t('Założenia','Assumptions')),('given',t('Dane','Givens')),('unknown',t('Szukane','Unknown')),('first_issue',t('Pierwszy problem','First issue')),('reason',t('Wyjaśnienie','Explanation'))]:
  if actual.get(key) is not None:lines.append(label+': '+present(actual[key]))
 steps=actual.get('steps')
 if isinstance(steps,list):lines.extend(str(i+1)+'. '+present(value,500) for i,value in enumerate(steps[:8]))
 for key in ('exact','result','solutions','answer'):
  if actual.get(key) is not None:lines.append(t('Wynik: ','Result: ')+present(actual[key])+(' '+present(actual['unit'],30) if actual.get('unit') else ''));break
 if len(lines)<2:lines.append(t('Narzędzie zwróciło stan: ','The tool returned status: ')+present(actual.get('status','unknown')))
 return {'status':'contextual_help','answer':'\n'.join(lines),'context_title':title,'answer_method':'current_tool_explanation','tool_status':actual.get('status')}
