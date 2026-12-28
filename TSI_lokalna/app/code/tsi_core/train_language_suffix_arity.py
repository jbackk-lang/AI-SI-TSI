from pathlib import Path
import json,random,torch
from torch.nn import functional as F
from language import InstructionBridge,encode_sentences,LANGUAGE_OPERATORS
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/language_suffix_arity';STORE.mkdir(exist_ok=True)
if list(STORE.glob('step_*.pt')):raise RuntimeError('Existing trial; inspect before resume')
torch.set_num_threads(1);torch.manual_seed(918342);r=random.Random(6718294)
model=InstructionBridge();previous=torch.load(ROOT/'artifacts/language_name_coverage/step_300.pt',weights_only=True,map_location='cpu');model.load_state_dict(previous['weights']);optimizer=torch.optim.AdamW(model.parameters(),lr=.0005);torch.set_rng_state(previous['torch_rng'])
for group in optimizer.param_groups:group['lr']=.0005
auxiliary=torch.nn.Linear(128,2);auxiliary.load_state_dict(previous['auxiliary_weights']);optimizer.add_param_group(dict(params=auxiliary.parameters(),lr=.0005));optimizer.load_state_dict(previous['optimizer']);hidden={}
for group in optimizer.param_groups:group['lr']=.0002
model.arguments.register_forward_pre_hook(lambda module,inputs:hidden.update(sequence=inputs[0]))
teacher=InstructionBridge();teacher_cp=torch.load(ROOT/'artifacts/best/language_prefix_300.pt',weights_only=True,map_location='cpu');teacher.load_state_dict(teacher_cp['weights']);teacher.eval()
for parameter in teacher.parameters():parameter.requires_grad_(False)
templates={
 'READ':['Podaj wartość {a}.','Jaka jest wartość {a}?','Odczytaj {a}.','Ile wynosi stan {a}?'],
 'NOT':['Podaj negację {a}.','Oblicz nie {a}.','Nie {a}.','Zaprzecz {a}.'],
 'AND':['Oblicz {a} i {b}.','Podaj {a} oraz {b}.','Koniunkcja {a} i {b}.','Czy {a} i {b}?'],
 'OR':['Oblicz {a} lub {b}.','Podaj alternatywę {a} lub {b}.','Alternatywa {a} i {b}.','Czy {a} lub {b}?'],
 'XOR':['Oblicz {a} albo {b}.','Podaj xor {a} i {b}.','Wyłącznie jedno: {a} albo {b}.','Alternatywa wykluczająca {a} i {b}.'],
 'IMPLIES':['Jeżeli {a}, to {b}.','Podaj implikację {a} do {b}.','Czy {a} implikuje {b}?','Oblicz: jeśli {a}, wtedy {b}.'],
 'EQUIV':['Czy {a} jest równoważne {b}?','Podaj równoważność {a} i {b}.','Oblicz {a} wtedy i tylko wtedy gdy {b}.','Równoważność {a} oraz {b}.']}
heldout={
 'READ':'Powiedz mi, jaka jest wartość {a}.','NOT':'Jaki jest wynik negacji {a}?','AND':'Jaki wynik daje {a} oraz {b}?','OR':'Jaki wynik daje {a} lub {b}?','XOR':'Jaki wynik daje {a} albo {b}?','IMPLIES':'Jeśli {a}, to {b}.','EQUIV':'Czy zachodzi równoważność {a} oraz {b}?'}
bodies={
 'READ':['wartość {a}','stan {a}','jaka jest wartość {a}'],
 'NOT':['negację {a}','nie {a}','zaprzeczenie {a}'],
 'AND':['{a} i {b}','{a} oraz {b}','koniunkcję {a} i {b}'],
 'OR':['{a} lub {b}','alternatywę {a} i {b}'],
 'XOR':['{a} albo {b}','xor {a} i {b}','alternatywę wykluczającą {a} i {b}'],
 'IMPLIES':['jeśli {a}, to {b}','implikację {a} do {b}','{a} implikuje {b}'],
 'EQUIV':['równoważność {a} i {b}','{a} wtedy i tylko wtedy gdy {b}','{a} jest równoważne {b}']}
prefixes=['','Proszę, podaj ','Oblicz ','Sprawdź: ','Powiedz mi, ','Jaki wynik daje ','Czy możesz podać ','Określ ','Rozstrzygnij: ']
suffixes=['.','?',' proszę.',' teraz.',' dla podanych faktów.',' dla tych danych?',' na podstawie tych informacji.',' w tej pamięci.',' bez zmiany faktów.',' korzystając z tych danych.']
newforms={op:'Na tej podstawie, proszę ustal jaki jest wynik: '+bodies[op][0]+' dla tych danych?' for op in LANGUAGE_OPERATORS}
outer=['Proszę ','Czy możesz ','Z podanych faktów, ','Dla tych danych ','Na tej podstawie, ']
verbs=['określ, ','podaj ','ustal ','sprawdź ','powiedz mi, ']
frames=['jaki wynik daje ','jaki jest wynik: ','wartość logiczną: ','wynik operacji: ','']
abc='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789';reserved=set();training_names=set(json.loads((ROOT/'artifacts/language_name_coverage/training_names_seen.json').read_text()))
def row(op,a,b,template,group):
 import string
 pieces=[];positions={};length=0
 for literal,key,format_spec,conversion in string.Formatter().parse(template):
  pieces.append(literal);length+=len(literal)
  if key is not None:
   value={'a':a,'b':b}[key];positions[key]=[length,length+len(value)-1];pieces.append(value);length+=len(value)
 text=''.join(pieces);spans=positions['a']+(positions['a'] if op in ['READ','NOT'] else positions['b'])
 return dict(text=text,operator=LANGUAGE_OPERATORS.index(op),spans=spans,group=group,a=a,b=b)

tests=[]
for op in LANGUAGE_OPERATORS:
 for i in range(24):
  a='probe'+''.join(r.choices(abc,k=6));b='query'+''.join(r.choices(abc,k=6));reserved.update([a,b])
  tests.append(row(op,a,b,templates[op][i%4],'new_names_known_forms'));tests.append(row(op,a,b,heldout[op],'previously_heldout_forms_now_development'));tests.append(row(op,a,b,newforms[op],'new_combinations_of_known_phrases'))
for x in json.loads((ROOT/'artifacts/language_broad_frozen.json').read_text(encoding='utf-8')):
 a,b=x['arguments'];first=x['instruction'].find(a);second=first if a==b else x['instruction'].find(b,first+len(a));tests.append(dict(text=x['instruction'],operator=LANGUAGE_OPERATORS.index(x['operator']),spans=[first,first+len(a)-1,second,second+len(b)-1],group='diagnostic_'+x['family'],a=a,b=b));reserved.update([a,b])
(STORE/'monitor_frozen.json').write_text(json.dumps(tests,ensure_ascii=False),encoding='utf-8')
current_family=0
polish_stems=['pamięć','dane','źródło','moduł','różnica','miara','siła','część','próg','węzeł','liczba','las','kot','pies','żar']
def word():
 for attempt in range(10000):
  if current_family==0:name=''.join(r.choices(abc,k=r.randrange(3,13)))
  elif current_family==1:name=r.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ')
  elif current_family==2:name='nazwa'+str(r.randrange(1,50000))
  elif current_family==3:name=r.choice(polish_stems)+r.choice(['',str(r.randrange(1,100)),r.choice('ABCDEFGHIJKLMNOP')])
  else:name=''.join(r.choices(abc,k=r.randrange(1,4)))
  if name not in reserved:training_names.add(name);return name
 raise RuntimeError('Training name generation exhausted')

def evaluate():
 groups={};model.eval()
 with torch.no_grad():
  for i in range(0,len(tests),64):
   rows=tests[i:i+64];op,span=model(encode_sentences([x['text'] for x in rows]));op=op.argmax(-1);span=span.argmax(-1)
   for k,x in enumerate(rows):
    g=groups.setdefault(x['group'],dict(n=0,operator=0,arguments=0,exact=0));g['n']+=1;o=int(op[k])==x['operator'];arity=2 if LANGUAGE_OPERATORS[x['operator']] in ['READ','NOT'] else 4;a=span[k].tolist()[:arity]==x['spans'][:arity];g['operator']+=o;g['arguments']+=a;g['exact']+=o and a
 return groups
report=dict(state='running',parameters=sum(p.numel() for p in model.parameters()),training_only_auxiliary_parameters=sum(p.numel() for p in auxiliary.parameters()),checks=[],scope='Required argument heads only; unary READ/NOT ignore unused second span; suffix distractors; frozen fact memory and logic')
for step in range(1,201):
 rows=[]
 for j in range(56):
  op=LANGUAGE_OPERATORS[j%7];current_family=(step+j)%5;a=word();b=word()
  while a==b:b=word()
  if j%4==0:template=r.choice(templates[op])
  elif j%4==1:template=r.choice(prefixes)+r.choice(bodies[op])+r.choice(suffixes)
  elif j%4==2:template=r.choice(outer)+r.choice(verbs)+r.choice(frames)+r.choice(bodies[op])+r.choice(suffixes)
  else:template=r.choice(outer)+'proszę '+r.choice(verbs)+r.choice(frames)+r.choice(bodies[op])+r.choice(suffixes)
  rows.append(row(op,a,b,template,'train'))
 model.train();tokens=encode_sentences([x['text'] for x in rows]);operator,spans=model(tokens);gold=torch.tensor([x['operator'] for x in rows]);boundaries=torch.tensor([x['spans'] for x in rows]);optimizer.zero_grad();head_mask=torch.ones_like(boundaries,dtype=torch.bool);head_mask[(gold==0)|(gold==6),2:]=False
 loss=F.cross_entropy(operator,gold)+F.cross_entropy(spans.reshape(-1,tokens.shape[1])[head_mask.reshape(-1)],boundaries.reshape(-1)[head_mask.reshape(-1)])
 with torch.no_grad():teacher_operator,teacher_spans=teacher(tokens);operator_correct=teacher_operator.argmax(-1)==gold;spans_correct=((teacher_spans.argmax(-1)==boundaries)|~head_mask).all(-1)
 if operator_correct.any():loss+=2*F.kl_div(F.log_softmax(operator[operator_correct],-1),F.softmax(teacher_operator[operator_correct],-1),reduction='batchmean')
 if spans_correct.any():
  selected=(head_mask&spans_correct.unsqueeze(-1)).reshape(-1);loss+=F.kl_div(F.log_softmax(spans.reshape(-1,tokens.shape[1])[selected],-1),F.softmax(teacher_spans.reshape(-1,tokens.shape[1])[selected],-1),reduction='batchmean')
 auxiliary_logits=auxiliary(hidden['sequence']);tags=torch.zeros_like(tokens)
 for i,x in enumerate(rows):
  for begin,end in [x['spans'][:2],x['spans'][2:]]:tags[i,begin:end+1]=1
 valid=tokens.ne(0);counts=torch.bincount(tags[valid],minlength=2).float();weights=counts.sum()/counts.clamp_min(1)/2
 loss+=.2*F.cross_entropy(auxiliary_logits[valid],tags[valid],weight=weights)
 assert torch.isfinite(loss);loss.backward();assert all(p.grad is None or torch.isfinite(p.grad).all() for p in list(model.parameters())+list(auxiliary.parameters()));torch.nn.utils.clip_grad_norm_(model.parameters(),1);optimizer.step();assert all(torch.isfinite(p).all() for p in list(model.parameters())+list(auxiliary.parameters()))
 path=STORE/f'step_{step}.pt';tmp=path.with_suffix('.tmp');torch.save(dict(weights=model.state_dict(),auxiliary_weights=auxiliary.state_dict(),optimizer=optimizer.state_dict(),step=step,torch_rng=torch.get_rng_state(),rng=r.getstate(),operators=LANGUAGE_OPERATORS,model_kind='instruction_bridge',max_instruction=160,source='artifacts/language_name_coverage/step_300.pt',last_batch=rows),tmp);tmp.replace(path)
 if step%50==0:
  entry=dict(step=step,groups=evaluate(),loss=float(loss.detach()));report['checks'].append(entry);print(entry,flush=True);(ROOT.parents[1]/'outputs/TSI_JEZYK_DOPISKI_ARGUMENTY.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
report['state']='completed_requires_fresh_end_to_end_test';(STORE/'training_names_seen.json').write_text(json.dumps(sorted(training_names)),encoding='utf-8');(ROOT.parents[1]/'outputs/TSI_JEZYK_DOPISKI_ARGUMENTY.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
