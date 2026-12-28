"""Bounded eight-example overfit check, followed by fresh paraphrases.
Teaching-set success is deliberately NOT reported as general conversation skill.
"""
import copy,hashlib,json,random,time,sys
from pathlib import Path
import torch
from torch.nn import functional as F
from tokenizers import Tokenizer
from native_generator import Generator
W=Path(__file__).resolve().parent
FOCUS='--focus-values' in sys.argv
REPLAY='--replay' in sys.argv or FOCUS
R=W/('language-value-focus-20261026-v1' if FOCUS else 'language-replay-repair-20261026-v1' if REPLAY else 'language-learnability-20261026-v1');R.mkdir(exist_ok=True)
assert not (R/'protocol.json').exists()
torch.set_num_threads(2);torch.manual_seed(261027);rng=random.Random(261027)
path=W/('language-replay-repair-20261026-v1/candidate.pt' if FOCUS else 'language-learnability-20261026-v1/candidate.pt' if REPLAY else 'clean-language-reference-20261026-v1/candidate.pt');cp=torch.load(path,map_location='cpu',weights_only=True)
model=Generator(**cp['config']);model.load_state_dict(cp['weights']);tok=Tokenizer.from_str(cp['tokenizer_json'])
bos,user,assistant,eos,pad=[tok.token_to_id(s) for s in ['[BOS]','[USER]','[ASSISTANT]','[EOS]','[PAD]']]
train=[
 ('Cześć!','Cześć.'),
 ('Cześć. Masz chwilę na rozmowę?','Tak, mam chwilę.'),
 ('Co to jest programowanie?','Programowanie to tworzenie instrukcji dla komputera.'),
 ('Chcę napisać opowieść o zagubionym psie. Od czego zacząć?','Zacznij od bohatera i jego celu.'),
 ('Ola ma czerwony plecak, a Jan niebieski. Jakiego koloru jest plecak Oli?','Plecak Oli jest czerwony.'),
 ('Ola ma plecak. Jakiego koloru jest plecak Oli?','Nie podano koloru plecaka.'),
 ('Spotkanie było o 8. Zmiana: spotkanie będzie o 15. O której jest teraz spotkanie?','Spotkanie jest o 15.'),
 ('Użytkownik: Mam na imię Marek. Pojadę do Torunia w sobotę.\nTSI: Przyjąłem informację.\nUżytkownik: Zmiana planu: pojadę w niedzielę.\nTSI: Przyjąłem zmianę.\nUżytkownik: Jak mam na imię i jaki jest mój aktualny plan?','Marek jedzie do Torunia w niedzielę.'),
]
fresh=[
 ('Hej! Masz chwilkę?','Relevant greeting'),
 ('Wyjaśnij, czym jest programowanie.','Relevant explanation'),
 ('Chcę napisać opowieść o zagubionym kocie. Co radzisz?','Relevant writing advice'),
 ('Ola ma niebieski plecak, a Jan czerwony. Jakiego koloru jest plecak Oli?','Plecak Oli jest niebieski.'),
 ('Jan ma czerwony plecak. Nie wiem, jaki plecak ma Ola. Podaj kolor plecaka Oli.','Unknown, do not borrow Jan colour'),
 ('Spotkanie było o 17. Zmiana: spotkanie będzie o 9. O której jest teraz spotkanie?','Spotkanie jest o 9.'),
]
def write(n,v):(R/n).write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
def pack(q,a):return [bos,user]+tok.encode(q).ids+[assistant],tok.encode(a).ids+[eos]
old=json.loads((W/'direct-cross-decoder-20261023-v1/report.json').read_text(encoding='utf-8'))['outputs']['guard']
core=list(train);extra=[]
if REPLAY:
 for c,d in [('niebieski','czerwony'),('zielony','żółty'),('żółty','zielony'),('czerwony','niebieski')]:
  extra.extend([(f'Ola ma {c} plecak, a Jan {d}. Jakiego koloru jest plecak Oli?',f'Plecak Oli jest {c}.'),(f'Ola ma {c} plecak, a Jan {d}. Jakiego koloru jest plecak Jana?',f'Plecak Jana jest {d}.')])
 for a,b in [(7,14),(14,7),(11,18),(18,11)]:extra.append((f'Spotkanie było o {a}. Zmiana: spotkanie będzie o {b}. O której jest teraz spotkanie?',f'Spotkanie jest o {b}.'))
 extra.extend([('Jan ma czerwony plecak. Nie wiem, jaki plecak ma Ola. Podaj kolor plecaka Oli.','Nie podano koloru plecaka Oli.'),('Jan ma niebieski plecak. Nie wiem, jaki plecak ma Ola. Podaj kolor plecaka Oli.','Nie podano koloru plecaka Oli.')])
 train=list(dict.fromkeys(train+extra))
supervision=train+([(r['prompt'],r['answer']) for r in old] if REPLAY else [])
encoded=[pack(q,a) for q,a in supervision]
role_pairs={}
if FOCUS:
 for i,(q,a) in enumerate(train):
  if 'plecak, a' in q:role_pairs.setdefault(q.split('Jakiego koloru')[0],[]).append(i)
 role_pairs=[v for v in role_pairs.values() if len(v)==2]
 assert role_pairs
def loss(indices):
 rows=[encoded[i] for i in indices];length=max(len(p)+len(g)-1 for p,g in rows)
 x=torch.full((len(rows),length),pad,dtype=torch.long);y=torch.full_like(x,-100)
 for j,(p,g) in enumerate(rows):x[j,:len(p)+len(g)-1]=torch.tensor(p+g[:-1]);y[j,len(p)-1:len(p)-1+len(g)]=torch.tensor(g)
 logits=model(x);terms=F.cross_entropy(logits.reshape(-1,model.config['vocab']),y.reshape(-1),ignore_index=-100,reduction='none').reshape_as(y)
 weights=(y!=-100).to(terms.dtype)
 if FOCUS:
  for j,index in enumerate(indices):
   q,a=supervision[index]
   if 'plecak, a' not in q:continue
   for colour in ['czerwony','niebieski','zielony','żółty']:
    if a.endswith(colour+'.'):
     start=a.rfind(colour);end=start+len(colour)
     for ti,(c,d) in enumerate(tok.encode(a).offsets):
      if d>start and c<end:weights[j,len(rows[j][0])-1+ti]=12.0
 return (terms*weights).sum()/weights.sum()
@torch.inference_mode()
def answer(q):
 model.eval();ids=pack(q,'')[0];out=[];ended=False
 for _ in range(160):
  if len(ids)>=model.config['context']:break
  t=int(model(torch.tensor([ids]))[0,-1].argmax())
  if t==eos:ended=True;break
  out.append(t);ids.append(t)
 return dict(text=tok.decode(out),ended_with_eos=ended)
def evaluate(rows):
 out=[]
 for q,a in rows:
  reply=answer(q);out.append(dict(prompt=q,target=a,generated=reply['text'],ended_with_eos=reply['ended_with_eos'],exact=reply['ended_with_eos'] and reply['text']==a))
 return out
write('protocol.json',dict(parent=str(path.relative_to(W)),parent_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),training_examples=train,fresh_examples=fresh,max_steps=200,max_training_seconds=180,learning_rate=0.0001 if REPLAY else 0.0003,production_changed=False,purpose='Balanced replay and counterfactual repair' if REPLAY else 'Learnability sanity check; memorization is not generalization; no old-skill constraint during optimization, losses measured afterward',prior_probes_reused_for_diagnosis_not_independent_test=REPLAY))
if FOCUS:write('value-focus.json',dict(correct_value_token_training_weight=12,paired_questions_share_facts_but_ask_different_entity=True,output_constraints=False,selection_requires_all_18_protected=True))
before=evaluate(train);write('before.json',before);print(json.dumps(dict(phase='baseline',teaching_correct=sum(r['exact'] for r in before))),flush=True)
optimizer=torch.optim.AdamW(model.parameters(),lr=0.0001 if REPLAY else 0.0003,weight_decay=0.01);start=time.monotonic();history=[];best=copy.deepcopy(model.state_dict());bestcorrect=sum(r['exact'] for r in before);selected=0
for step in range(1,201):
 if (R/'STOP').exists():break
 indices=(rng.sample(range(8),2)+role_pairs[(step-1)%len(role_pairs)]+rng.sample(range(len(train),len(supervision)),2)) if FOCUS else (rng.sample(range(8),2)+rng.sample(range(8,len(train)),2)+rng.sample(range(len(train),len(supervision)),2)) if REPLAY else rng.sample(range(8),4)
 model.train();optimizer.zero_grad(set_to_none=True);v=loss(indices);v.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.0);optimizer.step()
 if step%10==0:print(json.dumps(dict(phase='learning',step=step,loss=float(v.detach()),seconds=round(time.monotonic()-start,1))),flush=True)
 timed=time.monotonic()-start>=180
 if step%25==0 or timed:
  outputs=evaluate(train);correct=sum(r['exact'] for r in outputs)
  oldoutputs=evaluate([(r['prompt'],r['answer']) for r in old]) if REPLAY else []
  retained=sum(r['exact'] for r in oldoutputs)
  row=dict(step=step,correct=correct,total=len(train),protected_correct=retained if REPLAY else None,loss=float(v.detach()));history.append(row);write('progress.json',row);write('latest-teaching-outputs.json',outputs)
  if REPLAY:write('latest-protected-outputs.json',oldoutputs)
  if correct>=bestcorrect and (not FOCUS or retained==len(old)):bestcorrect=correct;best=copy.deepcopy(model.state_dict());selected=step
  print(json.dumps(row),flush=True)
  if correct==len(train) and (not REPLAY or retained==len(old)):break
 if timed:break
model.load_state_dict(best);target=R/'candidate.pt'
torch.save(dict(format=cp['format'],config=model.config,tokenizer_json=tok.to_str(),weights=model.state_dict(),selected_step=selected,parent_sha256=hashlib.sha256(path.read_bytes()).hexdigest()),target)
teaching=evaluate(train);write('teaching-after.json',teaching);new=evaluate(fresh);write('fresh-after.json',new)
protected=evaluate([(r['prompt'],r['answer']) for r in old]);write('protected-after.json',protected)
result=dict(steps=step,selected_step=selected,teaching_before=sum(r['exact'] for r in before),teaching_after=sum(r['exact'] for r in teaching),teaching_total=len(train),protected_correct=sum(r['exact'] for r in protected),protected_total=len(protected),history=history,fresh_requires_manual_review=True,production_changed=False,qualified_for_deployment=False,checkpoint_sha256=hashlib.sha256(target.read_bytes()).hexdigest());write('result.json',result);print(json.dumps(result),flush=True)
