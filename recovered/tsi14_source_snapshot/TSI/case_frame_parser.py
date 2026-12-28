"""Conservative case-based assignment: enumerate readings, enforce grammar, retain ambiguity."""
import re,json,itertools
from pathlib import Path
from polish_matrices import PolishMatrices
from functools import lru_cache
QUESTION_ROLES={'kto':'actor','komu':'recipient','co':'object','kogo':'object','czego':'object','czym':'object','kiedy':'time','gdzie':'location'}
ACTION_ALIASES={'dawać':'przekazuje','przekazywać':'przekazuje','wręczać':'przekazuje','dać':'przekazuje','przekazać':'przekazuje','wręczyć':'przekazuje','wysyłać':'wysyla','wysłać':'wysyla','odbierać':'odbiera','odebrać':'odbiera','czytać':'czyta','przeczytać':'przeczytal','pracować':'pracuje','naprawiać':'naprawia','naprawić':'naprawia','kupować':'kupuje','kupić':'kupuje','otwierać':'otwiera','zamykać':'zamyka','lubić':'lubi','posiadać':'posiada','mieć':'posiada','zwracać':'zwraca','oddawać':'zwraca'}

def action_key(lemma,fold):return ACTION_ALIASES.get(lemma,fold(lemma))

@lru_cache(maxsize=1)
def rules():
 path=Path(__file__).parent/'data/polish_grammar_rules.json'
 if not path.exists():path=Path(__file__).parent/'polish_grammar_rules.json'
 return json.loads(path.read_text(encoding='utf-8'))
def partitions(tokens):
 if not tokens:yield [];return
 for n in range(1,min(4,len(tokens))+1):
  for rest in partitions(tokens[n:]):yield [' '.join(tokens[:n])]+rest

def parse_cases(sentence,question,fold,morph):
 original=sentence.strip();text=original.strip(' .?!');condition=''
 normalized=fold(text)
 if re.search(r'\b(albo|lub|oraz|wedlug|podobno|prawdopodobnie|nigdy|zawsze|kazdy|wszyscy|zaden)\b',normalized):return None,'Alternatywa, kwantyfikator lub pochodzenie wymagają osobnej analizy.'
 if normalized.startswith(('jesli ','jezeli ')):
  match=re.fullmatch(r'(?:jeśli|jesli|jeżeli|jezeli) (.+?)(?:,\s*(?:to\s+)?|\s+to\s+)(.+)',text,re.I)
  if not match:return None,'Nie rozdzielono warunku i skutku.'
  condition=fold(match[1]);text=match[2]
 if question:text=re.sub(r'^czy\s+','',text,flags=re.I)
 tokens=re.findall(r'[^\W\d_]+|\d+|[^\w\s]',text,re.UNICODE)
 if any(not re.fullmatch(r'[^\W\d_]+',t,re.UNICODE) for t in tokens):return None,'Interpunkcja lub liczebnik wymagają dodatkowej reguły składni.'
 slot='';qmap=QUESTION_ROLES
 if question and tokens and fold(tokens[0]) in qmap:slot=qmap[fold(tokens.pop(0))]
 if any(fold(t) in ('i','ale','bo','który','ktory','która','ktora','ktore','aby') for t in tokens):return None,'Zdanie złożone wymaga osobnej analizy.'
 if len(tokens)>96:return None,'Zdanie przekracza zakres obecnej składni.'
 allrows=[morph.lookup(t) for t in tokens]
 finite=[(i,row) for i,rows in enumerate(allrows) for row in rows if row.get('source')=='Morfeusz/SGJP' and row.get('kind') in ('fin','praet','bedzie') and row.get('mood')!='imperative']
 positions={i for i,row in finite}
 if len(positions)!=1:return None,'Nie rozpoznano jednoznacznego pojedynczego orzeczenia.'
 at=next(iter(positions));verb_rows=[row for i,row in finite if i==at];neg=False;removed={at}
 for i,token in enumerate(tokens):
  if fold(token)=='nie':
   if i!=at-1:return None,'Nie ustalono zakresu przeczenia.'
   neg=True;removed.add(i)
 possible=[]
 for verb in verb_rows:
  if verb.get('mood')=='imperative':continue
  lemma=verb['lemma'];modal='actual';action_row=verb;local_removed=set(removed)
  if lemma=='być' and not condition and slot in ('','actor'):
   from copular_clause import frames as copular_frames
   possible.extend(copular_frames(tokens,allrows,verb,removed,slot,neg,original,morph,fold))
  modalmap={'móc':'mozliwosc','musieć':'obowiazek','chcieć':'zamiar','planować':'plan'}
  if lemma in modalmap:
   infinitives=[(i,r) for i,rows in enumerate(allrows) for r in rows if r.get('kind')=='inf']
   if len({i for i,r in infinitives})!=1:continue
   inf_i,action_row=infinitives[0];local_removed.add(inf_i);lemma=action_row['lemma'];modal=modalmap[verb['lemma']]
  valency=morph.grammar.valency(lemma,neg)
  if valency is None:continue
  reflexive=[i for i,t in enumerate(tokens) if fold(t)=='sie']
  if bool(reflexive)!=bool(valency.get('reflexive')):continue
  local_removed.update(reflexive)
  object_case=valency['object_case']
  time='';location='';extra=[];pp_roles=[];failed=False
  # Prepositional case government is checked before assigning remaining noun roles.
  for i,token in enumerate(tokens):
   if i in local_removed:continue
   prep=fold(token)
   if prep in ('jutro','wczoraj','dzisiaj','dzis'):
    if time:failed=True;break
    time='dzisiaj' if prep=='dzis' else prep;local_removed.add(i);continue
   if prep not in rules()['prepositions']:continue
   choices=[]
   for count in range(1,min(4,len(tokens)-i)):
    indexes=list(range(i+1,i+1+count))
    if any(j in local_removed for j in indexes):break
    phrase=' '.join(tokens[j] for j in indexes)
    for case in morph.grammar.prep_cases(prep):
     for candidate in morph.noun_options(phrase,case):choices.append((indexes,candidate))
   if not choices:failed=True;break
   longest=max(len(indexes) for indexes,row in choices);choices=[(indexes,row) for indexes,row in choices if len(indexes)==longest]
   meaning={(row['lemma'],row['number'],row['case']) for indexes,row in choices}
   if len(meaning)!=1:failed=True;break
   indexes,row=choices[0];local_removed.update([i]+indexes);base=fold(row['lemma'])
   days={'poniedzialek','wtorek','sroda','czwartek','piatek','sobota','niedziela'}
   if base in days:
    if time:failed=True;break
    time=base;pp_roles.append({'role':'time','lemma':row['lemma'],'case':row['case'],'number':row['number'],'gender':row['gender'],'source':row['source'],'surface':' '.join(tokens[j] for j in indexes)})
   elif prep in ('w','we','na') and row['case']=='loc':
    location=base;pp_roles.append({'role':'location','lemma':row['lemma'],'case':row['case'],'number':row['number'],'gender':row['gender'],'source':row['source'],'surface':' '.join(tokens[j] for j in indexes)})
   else:extra.append((prep,base,row['number'],row['case']))
  if failed:continue
  before=[token for i,token in enumerate(tokens) if i<at and i not in local_removed];after=[token for i,token in enumerate(tokens) if i>at and i not in local_removed]
  if len(before)+len(after)>8:continue
  candidates=[]
  for left in partitions(before):
   for right in partitions(after):
    phrases=left+right
    if len(phrases)>3:continue
    role_options=[]
    for phrase in phrases:
     options=[]
     for role,case in [('actor','nom'),('object',object_case),('recipient','dat' if valency['recipient'] else None)]:
      if role==slot or case is None or not morph.grammar.role_allows('noun',role):continue
      for row in morph.noun_options(phrase,case):options.append((role,row))
     role_options.append(options)
    for assignment in itertools.product(*role_options):
     roles={role:row for role,row in assignment}
     if len(roles)!=len(assignment):continue
     if slot!='actor' and 'actor' not in roles:continue
     if valency['object_required'] and slot!='object' and 'object' not in roles:continue
     subject=roles.get('actor')
     if subject and not morph.grammar.subject_agrees(subject,verb):continue
     # Do not accept first/second-person agreement with an explicit third-person noun subject.
     if subject and verb.get('person') in ('pri','sec'):continue
     candidates.append(roles)
  for roles in candidates:
   frame={'action_lemma':lemma,'actor':'','action':action_key(lemma,fold),'object':'','recipient':'','time':time,'location':location,'tense':verb.get('tense','present'),'modal':modal,'negated':neg,'condition':condition,'source':original,'question_slot':slot,'aspect':action_row.get('aspect',''),'actor_number':'','object_number':'','recipient_number':'','prepositions':extra,'case_assignments':list(pp_roles),'role_modifiers':{},'rule_trace':{'verb':lemma,'case_vector':valency['required_case_vector'],'negation_transform':valency['negation_transform'],'case_columns':list(morph.grammar.report()['case_columns'])}}
   for role,row in roles.items():
    frame[role]=fold(row['lemma']);frame[role+'_number']=row['number'];frame['role_modifiers'][role]=row.get('modifiers',[]);frame['case_assignments'].append({'role':role,'surface':row['surface'],'lemma':row['lemma'],'case':row['case'],'number':row['number'],'gender':row['gender'],'source':row['source'],'modifiers':row.get('modifiers',[])})
   if slot:frame[slot]='*'
   possible.append(frame)
  if len(possible)>64:return None,'Zbyt wiele możliwych przypisań ról.'
 semantic={json.dumps({k:v for k,v in row.items() if k not in ('case_assignments','source')},sort_keys=True,ensure_ascii=False):row for row in possible}
 if len(semantic)==1:
  selected=next(iter(semantic.values()))
  for role_row in selected['case_assignments']:
   alternatives=[{k:v for k,v in entry.items() if k!='alternatives'} for candidate in possible for entry in candidate['case_assignments'] if entry['role']==role_row['role']]
   variants={json.dumps(entry,sort_keys=True,ensure_ascii=False):entry for entry in alternatives}
   role_row['alternatives']=list(variants.values())
   for feature in ('gender','case','number'):
    values={entry.get(feature) for entry in alternatives}
    if len(values)>1:role_row[feature]=None
  return selected,None
 if len(semantic)>1:return None,'Odmiana dopuszcza kilka różnych przypisań ról. Doprecyzuj, kto wykonuje czynność i czego ona dotyczy.'
 return None,'Nie potwierdzono zgodności przypadków, liczby, rodzaju lub rekcji czasownika; nie wybieram ról według kolejności słów.'
