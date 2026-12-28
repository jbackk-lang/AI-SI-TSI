"""Uniform, bounded explanation of the current tool request and selected field."""
import json,re,unicodedata

ENDPOINTS={'/api/academic':'academic','/api/story':'story','/api/run':'solve','/api/foundations':'foundations','/api/equation-analysis':'equation_study','/api/quantum-linear':'quantum_linear'}
def fold(text):return ''.join(c for c in unicodedata.normalize('NFKD',text.lower().replace('ł','l')) if not unicodedata.combining(c))
def present(value,limit=2500):
 if value is None:return ''
 if isinstance(value,(dict,list)):return json.dumps(value,ensure_ascii=False)[:limit]
 return str(value)[:limit]

def education_level(context):
 education=context.get('education_context') if isinstance(context,dict) else None
 level=education.get('level') if isinstance(education,dict) else None
 return level if type(level) is int and 1<=level<=15 else None


def teach_triangle(context,request,text,intent,language,hint_index):
 from triangle_course import run
 en=language=='en';t=lambda pl,english:english if en else pl
 level=education_level(context) or 8
 base=dict(request,language=language)
 candidate=re.fullmatch(
  r'(?:czy\s+|is\s+)?([+-]?\d+(?:[.,]\d+|/\d+)?)\s*(?:°|stopni(?:e)?|degrees?)?'
  r'\s*(?:(?:to\s+)?(?:dobry|poprawny)\s+wynik|correct|right)?[?.!]?',text.strip(),re.I)
 if candidate and intent=='explain':
  result=run(dict(base,action='check',student_answer=candidate[1]))
  if 'student' not in result:return result
  correct=result['student']['correct']
  answer=t('Tak, wynik jest poprawny.','Yes, the answer is correct.') if correct else t('Nie. Spróbuj jeszcze raz.','No. Try again.')
  if correct:
   return dict(status='contextual_help',answer=answer,student=result['student'],answer_method='student_answer_check')
  intent='hint'
 else:
  result=None
  answer=''
 actual=run(dict(base,action='hint',hint_index=0))
 if actual['status']!='ready':return actual
 model=actual['model']
 if intent=='reveal':
  solved=run(dict(base,action='reveal'))
  return dict(status='contextual_help',answer=solved['answer'],answer_method='current_tool_explanation')
 if model=='third' and level<=8:
  alpha,beta=(request['values'][key] for key in ('alpha','beta'))
  from triangle_course import number
  alpha,beta=number(alpha),number(beta)
  if intent=='explain':
   hint=t('Trzy kąty trójkąta razem mają 180°. Odejmujemy dwa znane kąty, żeby znaleźć trzeci.',
          'The three angles add up to 180°. Subtract the two known angles to find the third.')
  elif hint_index==0:
   hint=t(f'Dodaj {alpha}° i {beta}°.',f'Add {alpha}° and {beta}°.')
  else:
   hint=t(f'Ile brakuje od {alpha+beta}° do 180°?',f'How much more than {alpha+beta}° makes 180°?')
 else:
  hint=actual['hint']
  if model in ('third','exterior','right','equilateral','isosceles_apex','isosceles_base'):
   hint=t('W geometrii euklidesowej suma kątów wewnętrznych wynosi 180°. Sprawdź role kątów w tej zależności.',
          'In Euclidean geometry the interior angles sum to 180°. Check each angle’s role in this relation.')
  if level>=9:hint+='\n'+actual['formula']
  if level>=13 and model=='vectors':
   hint+='\n'+t('Z nierówności Cauchy’ego–Schwarza iloraz należy do [−1, 1]. Kąt wyznaczysz przez arccos.',
                 'By Cauchy–Schwarz the ratio lies in [−1, 1]. Apply arccos to find the angle.')
 response=dict(status='contextual_help',answer=(answer+'\n' if answer else '')+hint,
               hint_count=2 if model=='third' and level<=8 else actual['hint_count'],
               answer_method='student_answer_check' if result else 'triangle_level_guidance')
 if result:response['student']=result['student']
 return response


def teach_audit(result,context,language):
 level=education_level(context)
 if level is None or level<9 or result.get('status')!='equation_audit':
  return result
 en=language=='en';t=lambda pl,english:english if en else pl
 audit=result.get('audit_result',{})
 issue=next((row for row in audit.get('records',[]) if row.get('status')=='refuted'),{})
 notes=[]
 if issue.get('lost_solutions') not in (None,'','EmptySet'):
  notes.append(t('Utracona wartość spełnia wcześniejsze równanie, lecz odpada po tym kroku. Sprawdź ją w obu wierszach.',
                 'A lost value satisfies the earlier equation but fails this step. Substitute it in both lines.'))
 if issue.get('introduced_solutions') not in (None,'','EmptySet'):
  notes.append(t('Dodana wartość spełnia nowy zapis, lecz nie spełnia pierwotnego równania albo jest poza jego dziedziną.',
                 'An added value satisfies the new equation but fails the original one or lies outside its domain.'))
 if level>=13:
  notes.append(t('Warunek równoważności w zadanej dziedzinie: oba zbiory rozwiązań muszą być równe. Po skracaniu zachowaj wszystkie wykluczenia wynikające z pierwotnych mianowników.',
                 'Equivalence on the given domain requires equal solution sets. After cancellation, preserve exclusions from all original denominators.'))
 return dict(result,answer=result['answer']+('\n'+'\n'.join(notes) if notes else ''))


def respond(service,context,text='',role='helper',intent=None,language='pl',hint_index=0,root=None):
 en=language=='en';t=lambda pl,english:english if en else pl
 if intent=='check':
  from student_assessment import check as check_student
  return check_student(service,context,text,language,root)
 if isinstance(context,dict) and context.get('endpoint')=='/api/glossary':
  from glossary_reference import respond as glossary_response
  return glossary_response(root,context.get('request',{}).get('id'),language)
 if root is not None:
  from concept_reference import lookup
  definition=lookup(root,text,language,context)
  if definition:return definition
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
  return teach_triangle(context,request,text,intent,language,hint_index)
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
  education=context.get('education_context')
  if isinstance(education,dict) and type(education.get('level')) is int and 1<=education['level']<=15:
   topic=present(education.get('subject_title'),100);level=present(education.get('level_label'),80);goal=present(education.get('goal'),500)
   answer=t('Pracujemy nad: ','We are studying: ')+topic+' · '+level+'\n'+goal+'\n'+t('Wskaż pole danych lub wpisz zadanie. Zacznij od danych i szukanej wielkości; potem wybierzemy odpowiednią zależność.','Select a data field or enter a problem. Start with the givens and the unknown; then we can choose the relationship.')
   return {'status':'contextual_help','answer':answer,'answer_method':'education_scope','education_context':education}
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
 if isinstance(actual.get('answers'),list):
  explanations=[row.get('reply') or row.get('answer') for row in actual['answers'] if isinstance(row,dict)]
  explanations=[value for value in explanations if isinstance(value,str) and value.strip()]
  if explanations:return {'status':'contextual_help','answer':'\n\n'.join(explanations),'context_title':title,'answer_method':'concept_answer_content'}
 lines=[]
 if title:lines.append(title)
 for key,label in [('prompt',t('Treść','Problem')),('formula',t('Zależność','Relation')),('domain',t('Dziedzina','Domain')),('assumptions',t('Założenia','Assumptions')),('given',t('Dane','Givens')),('unknown',t('Szukane','Unknown')),('first_issue',t('Pierwszy problem','First issue')),('reason',t('Wyjaśnienie','Explanation'))]:
  if actual.get(key) is not None:lines.append(label+': '+present(actual[key]))
 steps=actual.get('steps')
 if isinstance(steps,list):lines.extend(str(i+1)+'. '+present(value,500) for i,value in enumerate(steps[:8]))
 for key in ('exact','result','solutions','answer'):
  if actual.get(key) is not None:lines.append(t('Wynik: ','Result: ')+present(actual[key])+(' '+present(actual['unit'],30) if actual.get('unit') else ''));break
 if len(lines)<2:lines.append(t('Wynik nie zawiera jeszcze objaśnienia. Wskaż pojęcie albo wielkość, którą chcesz omówić.','The result has no explanation yet. Select the concept or quantity you want to discuss.'))
 return {'status':'contextual_help','answer':'\n'.join(lines),'context_title':title,'answer_method':'current_tool_explanation','tool_status':actual.get('status')}
