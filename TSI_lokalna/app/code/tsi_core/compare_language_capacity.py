from pathlib import Path
import ast,string,copy,json,random,torch
from torch.nn import functional as F
from language import InstructionBridge,encode_sentences,LANGUAGE_OPERATORS
from language_growth import expand_language
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/language_capacity_comparison';STORE.mkdir(exist_ok=True)
if list(STORE.glob('*.pt')):raise RuntimeError('Existing comparison; inspect before resuming')
torch.set_num_threads(1);torch.manual_seed(5129384);r=random.Random(5291843)
config={}
for node in ast.parse((ROOT/'train_language_name_coverage.py').read_text(encoding='utf-8')).body:
 if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id in ['templates','bodies','prefixes','suffixes','outer','verbs','frames','polish_stems']:config[node.targets[0].id]=ast.literal_eval(node.value)
cp=torch.load(ROOT/'artifacts/language_name_coverage/step_300.pt',weights_only=True,map_location='cpu');source=InstructionBridge();source.load_state_dict(cp['weights']);grown=expand_language(source,128)
teacher=InstructionBridge();teacher.load_state_dict(torch.load(ROOT/'artifacts/best/language_prefix_300.pt',weights_only=True,map_location='cpu')['weights']);teacher.eval()
for p in teacher.parameters():p.requires_grad_(False)
tests=json.loads((ROOT/'artifacts/language_name_coverage/monitor_frozen.json').read_text(encoding='utf-8'));reserved={x[k] for x in tests for k in ['a','b']};seen=set(json.loads((ROOT/'artifacts/language_name_coverage/training_names_seen.json').read_text()))
def check(model):
 groups={};pred=[];model.eval()
 with torch.no_grad():
  for i in range(0,len(tests),64):
   rows=tests[i:i+64];o,p=model(encode_sentences([x['text'] for x in rows]));o=o.argmax(-1);p=p.argmax(-1)
   for k,x in enumerate(rows):
    correct=int(o[k])==x['operator'] and p[k].tolist()==x['spans'];g=groups.setdefault(x['group'],dict(n=0,exact=0));g['n']+=1;g['exact']+=correct;pred.append(correct)
 return groups,pred
max_difference=0.
with torch.no_grad():
 for i in range(0,len(tests),64):
  inputs=encode_sentences([x['text'] for x in tests[i:i+64]]);a,b=source(inputs);c,d=grown(inputs);max_difference=max(max_difference,float((a-c).abs().max()),float((b-d).abs().max()));assert torch.equal(a.argmax(-1),c.argmax(-1)) and torch.equal(b.argmax(-1),d.argmax(-1))
assert max_difference<1e-4
def word(family):
 for attempt in range(10000):
  if family==0:n=''.join(r.choices(string.ascii_letters+string.digits,k=r.randrange(3,13)))
  elif family==1:n=r.choice(string.ascii_uppercase)
  elif family==2:n='nazwa'+str(r.randrange(1,50000))
  elif family==3:n=r.choice(config['polish_stems'])+r.choice(['',str(r.randrange(1,100)),r.choice(string.ascii_uppercase)])
  else:n=''.join(r.choices(string.ascii_letters+string.digits,k=r.randrange(1,4)))
  if n not in reserved:seen.add(n);return n
 raise RuntimeError('Name generation exhausted')
def render(template,a,b,op):
 parts=[];positions={};length=0
 for literal,key,_,_ in string.Formatter().parse(template):
  parts.append(literal);length+=len(literal)
  if key is not None:value={'a':a,'b':b}[key];positions[key]=[length,length+len(value)-1];parts.append(value);length+=len(value)
 return dict(text=''.join(parts),operator=LANGUAGE_OPERATORS.index(op),spans=positions['a']+(positions['a'] if op in ['READ','NOT'] else positions['b']))
batches=[]
for step in range(100):
 rows=[]
 for j in range(70):
  op=LANGUAGE_OPERATORS[j%7];family=(step+j)%5;a=word(family);b=word(family)
  while a==b:b=word(family)
  if j%4==0:template=r.choice(config['templates'][op])
  elif j%4==1:template=r.choice(config['prefixes'])+r.choice(config['bodies'][op])+r.choice(config['suffixes'])
  else:template=r.choice(config['outer'])+('proszę ' if j%4==3 else '')+r.choice(config['verbs'])+r.choice(config['frames'])+r.choice(config['bodies'][op])+r.choice(config['suffixes'])
  rows.append(render(template,a,b,op))
 batches.append(rows)
torch.save(dict(batches=batches),STORE/'frozen_batches.pt');(STORE/'training_names_seen.json').write_text(json.dumps(sorted(seen)),encoding='utf-8')
baseline_groups,baseline=check(source);report=dict(state='running',initial_predictions_preserved=True,max_initial_logit_difference=max_difference,source='language_name_coverage/step_300.pt',baseline=baseline_groups,arms={})
for name,model in [('width64',source),('width128',grown)]:
 optimizer=torch.optim.AdamW(model.parameters(),lr=.0003);report['arms'][name]=dict(parameters=sum(p.numel() for p in model.parameters()),checks=[])
 for step,rows in enumerate(batches,1):
  model.train();tokens=encode_sentences([x['text'] for x in rows]);gold=torch.tensor([x['operator'] for x in rows]);boundaries=torch.tensor([x['spans'] for x in rows]);optimizer.zero_grad();o,p=model(tokens);loss=F.cross_entropy(o,gold)+F.cross_entropy(p.reshape(-1,tokens.shape[1]),boundaries.reshape(-1))
  with torch.no_grad():to,tp=teacher(tokens);oc=to.argmax(-1)==gold;pc=(tp.argmax(-1)==boundaries).all(-1)
  if oc.any():loss+=.5*F.kl_div(F.log_softmax(o[oc],-1),F.softmax(to[oc],-1),reduction='batchmean')
  if pc.any():loss+=.5*F.kl_div(F.log_softmax(p[pc].reshape(-1,tokens.shape[1]),-1),F.softmax(tp[pc].reshape(-1,tokens.shape[1]),-1),reduction='batchmean')
  assert torch.isfinite(loss);loss.backward();assert all(parameter.grad is None or torch.isfinite(parameter.grad).all() for parameter in model.parameters());torch.nn.utils.clip_grad_norm_(model.parameters(),1);optimizer.step();assert all(torch.isfinite(parameter).all() for parameter in model.parameters())
  dest=STORE/f'{name}_{step}.pt';tmp=dest.with_suffix('.tmp');torch.save(dict(weights=model.state_dict(),optimizer=optimizer.state_dict(),step=step,hidden_width=model.hidden_width,model_kind='instruction_bridge',torch_rng=torch.get_rng_state(),rng=r.getstate(),next_batch_index=step,frozen_batches='frozen_batches.pt'),tmp);tmp.replace(dest)
  if step%25==0:
   groups,pred=check(model);entry=dict(step=step,groups=groups,lost=sum(b and not c for b,c in zip(baseline,pred)),gained=sum(not b and c for b,c in zip(baseline,pred)),loss=float(loss.detach()));report['arms'][name]['checks'].append(entry);print(name,entry,flush=True);(ROOT.parents[1]/'outputs/TSI_JEZYK_POJEMNOSC_POROWNANIE.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
report['state']='completed_requires_fresh_validation';(ROOT.parents[1]/'outputs/TSI_JEZYK_POJEMNOSC_POROWNANIE.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
