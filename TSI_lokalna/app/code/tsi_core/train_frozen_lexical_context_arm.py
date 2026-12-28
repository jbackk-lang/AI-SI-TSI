from pathlib import Path
import json,random,hashlib,torch
from torch.nn import functional as F
from tsi import TSI
from word_language import WordInstructionBridge,tokenize
from word_attention import WordAttentionBridge
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/lexical_frozen_context_comparison'/__import__('sys').argv[1];STORE.mkdir(parents=True,exist_ok=True)
if list(STORE.glob('step_*.pt')):raise RuntimeError('Existing run: inspect before resume')
torch.set_num_threads(1);torch.manual_seed(821934);r=random.Random(192834)
base_path=ROOT/'artifacts/best/null_gate_75.pt';base=TSI(base_path);model=WordAttentionBridge(base.model);optimizer=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=.002);snapshot={k:v.clone() for k,v in base.model.state_dict().items()}
pool=torch.load(ROOT/'artifacts/word_language_stabilization/frozen_pool.pt',weights_only=True)['batches']
torch.save(dict(batches=pool),STORE/'frozen_pool.pt')
source=torch.load(ROOT/'artifacts/word_lexical_comparison/lexical/step_1950.pt',weights_only=True,map_location='cpu')
assert source['base_sha']==base.checkpoint_sha256
from word_lexical_attention import WordLexicalAttention
model=WordLexicalAttention(base.model);model.load_trainable_state(source['weights'])
for parameter in model.context.parameters():parameter.requires_grad_(False)
optimizer=torch.optim.AdamW(list(model.operator.parameters())+list(model.arguments.parameters()),lr=.0002);optimizer.add_param_group(dict(params=list(model.attention_score.parameters())+list(model.attention_delta.parameters()),lr=.0002));
context_snapshot={k:v.clone() for k,v in model.context.state_dict().items()}
for name,parameter in model.named_parameters():
 if name.startswith('lexical_'):parameter.requires_grad_(False)
lexical_snapshot={k:v.clone() for k,v in model.state_dict().items() if k.startswith('lexical_')}
for group in optimizer.param_groups[:3]:group['lr']=.0002
optimizer.add_param_group(dict(params=[p for n,p in model.named_parameters() if n.startswith('lexical_')],lr=.0002))
optimizer.load_state_dict(source['optimizer'])
if __import__('sys').argv[1]=='adapt_context':
 for parameter in model.context.parameters():parameter.requires_grad_(True)
 optimizer.add_param_group(dict(params=list(model.context.parameters()),lr=.00001))
r.setstate(source['rng']);torch.set_rng_state(source['torch_rng'])
teacher=WordLexicalAttention(base.model);teacher.load_trainable_state(source['weights']);teacher.eval()
for parameter in teacher.parameters():parameter.requires_grad_(False)
training_names=set()
for batch in pool:
 for row in batch:
  training_names.update(row['text'][row['spans'][j]:row['spans'][j+1]+1] for j in [0,2])
(STORE/'training_names_seen.json').write_text(json.dumps(sorted(training_names),ensure_ascii=False),encoding='utf-8')

from language import LANGUAGE_OPERATORS
templates={
 'READ':['Podaj wartość {a}.','Jaka jest wartość {a}?','Odczytaj {a}.','Ile wynosi stan {a}?'],
 'NOT':['Podaj negację {a}.','Oblicz nie {a}.','Nie {a}.','Zaprzecz {a}.'],
 'AND':['Oblicz {a} i {b}.','Podaj {a} oraz {b}.','Koniunkcja {a} i {b}.','Czy {a} i {b}?'],
 'OR':['Oblicz {a} lub {b}.','Podaj alternatywę {a} lub {b}.','Alternatywa {a} i {b}.','Czy {a} lub {b}?'],
 'XOR':['Oblicz {a} albo {b}.','Podaj xor {a} i {b}.','Wyłącznie jedno: {a} albo {b}.','Alternatywa wykluczająca {a} i {b}.'],
 'IMPLIES':['Jeżeli {a}, to {b}.','Podaj implikację {a} do {b}.','Czy {a} implikuje {b}?','Oblicz: jeśli {a}, wtedy {b}.'],
 'EQUIV':['Czy {a} jest równoważne {b}?','Podaj równoważność {a} i {b}.','Oblicz {a} wtedy i tylko wtedy gdy {b}.','Równoważność {a} oraz {b}.']}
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
outer=['Proszę ','Czy możesz ','Z podanych faktów, ','Dla tych danych ','Na tej podstawie, ']
verbs=['określ, ','podaj ','ustal ','sprawdź ','powiedz mi, ']
frames=['jaki wynik daje ','jaki jest wynik: ','wartość logiczną: ','wynik operacji: ','']
def row(op,a,b,template,group):
 import string
 pieces=[];positions={};length=0
 for literal,key,format_spec,conversion in string.Formatter().parse(template):
  pieces.append(literal);length+=len(literal)
  if key is not None:
   value={'a':a,'b':b}[key];positions[key]=[length,length+len(value)-1];pieces.append(value);length+=len(value)
 text=''.join(pieces);spans=positions['a']+(positions['a'] if op in ['READ','NOT'] else positions['b'])
 return dict(text=text,operator=LANGUAGE_OPERATORS.index(op),spans=spans,group=group,a=a,b=b)
reserved=set()
for path in ROOT.glob('artifacts/**/*frozen.json'):
 data=json.loads(path.read_text(encoding='utf-8'))
 if not isinstance(data,list):continue
 for item in data:
  if not isinstance(item,dict):continue
  reserved.update(item[k] for k in ['a','b','query'] if isinstance(item.get(k),str))
  reserved.update(item.get('arguments',[]));reserved.update(item.get('queries',[]));reserved.update(n for n,v in item.get('facts',[]))
abc='abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
def new_name():
 for attempt in range(10000):
  value=''.join(r.choices(abc,k=r.choice([3,4,8,12])))
  if value not in reserved:training_names.add(value);return value
 raise RuntimeError('Name space exhausted')
distractor_footers=[' i podaj wynik.',' oraz zwróć rezultat.',' i wypisz odpowiedź.',' ale nie zmieniaj faktów.',' i pokaż wynik operacji.']
outer.extend(['W oparciu o zapisane informacje, ','Korzystając z zapisanych wartości, ','Zgodnie z tymi zapisami, '])
distractor_footers.extend([' a następnie przedstaw wynik.',' po czym podaj rezultat.',' a na końcu wypisz rezultat.'])
def balanced_rows():
 if (step-1951)%2==0:return pool[r.randrange(len(pool))]
 rows=[]
 for j in range(2):
  a=new_name();b=new_name()
  while b==a:b=new_name()
  prefix=r.choice(['Z uwzględnieniem zapisanych faktów, ', 'Biorąc pod uwagę dostępne wartości, ', 'Dla przedstawionych informacji, '])+r.choice(['oblicz ', 'podaj ', 'ustal '])
  footer=r.choice([' a następnie zapisz odpowiedź.', ' i zakończ wskazaniem wyniku.', ' po czym przedstaw odpowiedź.'])
  if __import__('sys').argv[1]in ['control','adapt_context']:
   prefixes_grid=['Na podstawie pamięci, ', 'Z podanych faktów, ', 'Dla tych danych, ', 'Na tej podstawie, ', 'W oparciu o zapisane informacje, ', 'Korzystając z zapisanych wartości, ']
   footers_grid=[' i podaj wynik.', ' oraz zwróć rezultat.', ' i wypisz odpowiedź.', ' ale nie zmieniaj faktów.', ' a następnie przedstaw wynik.', ' po czym podaj rezultat.']
   # Whole prefix/footer combinations withheld from this curriculum in all orders.
   cells=[(a,b) for a in range(6) for b in range(6) if a!=b and b!=(a+1)%6]
   index=((step-1951)//2*2+j)%len(cells);a_idx,b_idx=cells[index]
   prefix=prefixes_grid[a_idx]+['oblicz ', 'podaj ', 'ustal '][((step-1951)//2+j)%3]
   footer=footers_grid[b_idx]
  for op in LANGUAGE_OPERATORS:
   body=r.choice(bodies[op])
   for template in [body,prefix+body,body+footer,prefix+body+footer]:
    item=row(op,a,b,template,'paired_context')
    rendered=body.format(a=a,b=b);begin=item['text'].index(rendered);item['body_span']=[begin,begin+len(rendered)]
    rows.append(item)
 return rows

tests=json.loads((ROOT/'artifacts/language_name_coverage/monitor_frozen.json').read_text(encoding='utf-8'))
def targets(rows,tokens):
 values=[]
 for row,sentence in zip(rows,tokens):
  span=row['spans'];indices=[]
  for start,end in [(span[0],span[1]),(span[2],span[3])]:
   match=[i for i,(w,a,b) in enumerate(sentence) if a==start and b==end+1]
   if len(match)!=1:raise ValueError('Target is not an identifier token')
   indices.append(match[0])
  values.append(indices)
 return torch.tensor(values)
def evaluate():
 model.eval();groups={}
 with torch.no_grad():
  for i in range(0,len(tests),64):
   rows=tests[i:i+64];o,p,t=model([x['text'] for x in rows]);gold=targets(rows,t);ops=o.argmax(-1);args=p.argmax(-1)
   for k,row in enumerate(rows):
    arity=1 if row['operator'] in [0,6] else 2;oc=int(ops[k])==row['operator'];ac=torch.equal(args[k,:arity],gold[k,:arity]);g=groups.setdefault(row['group'],dict(n=0,operator=0,arguments=0,exact=0));g['n']+=1;g['operator']+=oc;g['arguments']+=ac;g['exact']+=oc and ac
 return groups
report=dict(state='running',trainable_parameters=sum(p.numel() for p in model.parameters() if p.requires_grad),shared_frozen_base_parameters=sum(p.numel() for p in base.model.parameters()),base_sha=base.checkpoint_sha256,checks=[],scope='Word tokenizer supplies syntax boundaries; operator and argument roles learned; frozen base supplies word vectors')
torch.set_rng_state(source['torch_rng'])
for step in range(1951,2001):
 rows=balanced_rows();model.train();optimizer.zero_grad();o,p,t=model([x['text'] for x in rows]);gold=torch.tensor([x['operator'] for x in rows]);args=targets(rows,t);mask=torch.ones_like(args,dtype=torch.bool);mask[(gold==0)|(gold==6),1]=False
 loss=F.cross_entropy(o,gold)+F.cross_entropy(p.reshape(-1,p.shape[-1])[mask.reshape(-1)],args.reshape(-1)[mask.reshape(-1)])
 with torch.no_grad():to,tp,tt=teacher([x['text'] for x in rows]);correct_op=to.argmax(-1)==gold;correct_args=((tp.argmax(-1)==args)|~mask).all(-1)
 if correct_op.any():loss+=.2*F.kl_div(F.log_softmax(o[correct_op],-1),F.softmax(to[correct_op],-1),reduction='batchmean')
 selected=(mask&correct_args.unsqueeze(-1)).reshape(-1)
 if selected.any():loss+=.2*F.kl_div(F.log_softmax(p.reshape(-1,p.shape[-1])[selected],-1),F.softmax(tp.reshape(-1,tp.shape[-1])[selected],-1),reduction='batchmean')
 assert torch.isfinite(loss);loss.backward();assert all(parameter.grad is None or torch.isfinite(parameter.grad).all() for parameter in model.parameters());torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad],1);optimizer.step();assert all(torch.isfinite(parameter).all() for parameter in model.parameters())
 path=STORE/f'step_{step}.pt';tmp=path.with_suffix('.tmp');torch.save(dict(weights=model.trainable_state(),optimizer=optimizer.state_dict(),step=step,model_kind='word_lexical_attention',base_sha=base.checkpoint_sha256,base_path=str(base_path),rng=r.getstate(),torch_rng=torch.get_rng_state(),source='word_lexical_comparison/lexical/step_1950.pt',branch_supervision=False,trainable_parameters=sum(p.numel() for p in model.parameters() if p.requires_grad),optimizer_initialization='source_three_groups_preserved_lexical_frozen_context_group_added_only_experiment',lexical_frozen=True,context_frozen=__import__('sys').argv[1]!='adapt_context',last_batch=rows,pool_file=str(STORE/'frozen_pool.pt')),tmp);tmp.replace(path)
 if step%50==0:
  assert all(torch.equal(v,lexical_snapshot[k]) for k,v in model.state_dict().items() if k.startswith('lexical_'))
  entry=dict(step=step,groups=evaluate(),loss=float(loss.detach()),base_bitwise_unchanged=all(torch.equal(v,snapshot[k]) for k,v in base.model.state_dict().items()),context_bitwise_unchanged=all(torch.equal(v,context_snapshot[k]) for k,v in model.context.state_dict().items()));report['checks'].append(entry);print(entry,flush=True);(ROOT.parents[1]/('outputs/TSI_CECHY_ZAMROZONE_KONTEKST_'+__import__('sys').argv[1]+'.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
(STORE/'training_names_seen.json').write_text(json.dumps(sorted(training_names)),encoding='utf-8');report['state']='completed_requires_fresh_end_to_end_validation';(ROOT.parents[1]/('outputs/TSI_CECHY_ZAMROZONE_KONTEKST_'+__import__('sys').argv[1]+'.json')).write_text(json.dumps(report,indent=2),encoding='utf-8')
