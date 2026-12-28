"""Train only core two on source-grounded correction; keep core one immutable."""
from pathlib import Path
import copy, hashlib, json, random, re, sys, time
import torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from dual_core import restore_dual
from source_spans import SOURCE_PATTERN
OUT=W/'dual-error-correction-v1'
OUT.mkdir(exist_ok=True)
if (OUT/'protocol.json').exists(): raise RuntimeError('Preserve existing experiment')
torch.set_num_threads(2);torch.manual_seed(2026102123);rng=random.Random(2026102123)
path=W/'dual-core-v1/dual.pt';source_sha=hashlib.sha256(path.read_bytes()).hexdigest()
cp=torch.load(path,weights_only=True);model=restore_dual(cp);tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
def fingerprint(module):
    h=hashlib.sha256()
    for k,v in sorted(module.state_dict().items()):h.update(k.encode());h.update(v.detach().cpu().numpy().tobytes())
    return h.hexdigest()
first_sha=fingerprint(model.cores[0]);router_sha=fingerprint(model.router)
for p in model.parameters():p.requires_grad_(False)
core=model.cores[1]
for n,p in core.named_parameters():
    if not n.startswith('retained.') or n.startswith('retained.language.expansion_context.'):p.requires_grad_(True)
def feedback(prompt,draft):
    quoted='\n'.join('> '+line for line in draft.strip().splitlines())
    return prompt+'\n\nBłędna odpowiedź pierwszego rdzenia (szkic, nie źródło):\n'+quoted+'\n\nSprawdź szkic na podstawie źródeł. Popraw błędy i podaj pełną odpowiedź z właściwym oznaczeniem źródła.'
data=json.loads((W/'dual-core-v1/dataset.json').read_text(encoding='utf-8'))
# Mine only training rows. None of the previous held-out errors enters training.
candidates=data['train_base'];rng.shuffle(candidates);train=[]
for row in candidates:
    if row.get('kind') not in ('dialogue_grounded','source_definition'):continue
    bad=model.answer(row['prompt'],max_new_tokens=70,core_number=1)['text']
    if bad.strip()==row['answer'].strip():continue
    train.append({**row,'original_prompt':row['prompt'],'draft':bad,'prompt':feedback(row['prompt'],bad)})
    print(json.dumps({'mined_errors':len(train)},ensure_ascii=True),flush=True)
    if len(train)>=16:break
if len(train)<8:raise RuntimeError('Insufficient actual training errors')
def fresh(names,objects):
    rows=[]
    for i in range(8):
        a,b=names[i%4],names[(i+1)%4];obj,other=objects[i%4],objects[(i+1)%4]
        sid=1+i%2;otherid=3-sid
        facts=[f'[S{sid}] {a} ma {obj}.',f'[S{otherid}] {b} ma {other}.']
        if i>=4:facts.reverse()
        prompt='Źródła:\n'+'\n'.join(facts)+f'\nPytanie: Co ma {a}?'
        rows.append({'kind':'dialogue_grounded','prompt':prompt,'answer':f'{a} ma {obj}. [S{sid}]','expected_source':f'S{sid}'})
    return rows
dev=fresh(['Dorota','Borys','Łucja','Paweł'],['linijkę','kubek','plecak','notes'])
test=fresh(['Irena','Hubert','Celina','Stefan'],['parasol','zegarek','pióro','koszyk'])
old_prompts={r['prompt'] for rows in data.values() if isinstance(rows,list) for r in rows if isinstance(r,dict) and 'prompt' in r}
assert not old_prompts.intersection(r['prompt'] for r in dev+test)
for rows in (dev,test):
    for row in rows:
        row['original_prompt']=row['prompt'];row['draft']=model.answer(row['prompt'],max_new_tokens=60,core_number=1)['text']
        row['prompt']=feedback(row['prompt'],row['draft'])
retention=data['retention']
def pack(rows):
    values=[]
    for row in rows:
        enc=tok.encode(row['prompt']);prefix=[bos,user]+enc.ids+[assistant]
        target=tok.encode((' ' if row.get('kind') in ('dialogue_grounded','source_definition') else '')+row['answer']).ids+[eos]
        ids=prefix+target
        if len(ids)>cp['config']['context']:raise RuntimeError('Context overflow; no truncation')
        groups=[0]*(len(ids)-1)
        for match in SOURCE_PATTERN.finditer(row['prompt']):
            for i,(a,z) in enumerate(enc.offsets):
                if z>match.start(2) and a<match.end(2):groups[i+1]=int(match[1])
        values.append((ids[:-1],[-100]*(len(prefix)-1)+target,len(prefix),groups,int(row.get('expected_source','S0')[1:])))
    n=max(len(v[0]) for v in values);x=torch.full((len(values),n),pad,dtype=torch.long);y=torch.full_like(x,-100);g=torch.zeros_like(x)
    for i,v in enumerate(values):x[i,:len(v[0])]=torch.tensor(v[0]);y[i,:len(v[1])]=torch.tensor(v[1]);g[i,:len(v[3])]=torch.tensor(v[3])
    labels=torch.tensor([v[4] for v in values])
    for i,label in enumerate(labels.tolist()):
        if label and not (g[i]==label).any():raise ValueError('Expected source missing from parsed input')
    return x,y,torch.tensor([v[2] for v in values]),g,labels
def loss(rows):
    x,y,p,g,label=pack(rows);lp,sel=core(x,p,g)
    return F.nll_loss(lp.flatten(0,1),y.flatten(),ignore_index=-100)+.5*F.cross_entropy(sel,label)
@torch.inference_mode()
def assess(rows):
    core.eval();return sum(float(loss([r])) for r in rows)/len(rows)
def generate(rows):
    result=[]
    for i,r in enumerate(rows):
        answer=model.answer(r['prompt'],max_new_tokens=80,core_number=2)
        result.append({**r,**answer,'exact':answer['text'].strip()==r['answer'].strip()})
        print(json.dumps({'evaluation_completed':i+1,'exact':result[-1]['exact']},ensure_ascii=True),flush=True)
    return result
baseline={'dev_loss':assess(dev),'retention_loss':assess(retention),'test':generate(test),'retention':generate(retention)}
(OUT/'dataset.json').write_text(json.dumps({'train':train,'dev':dev,'test':test,'retention':retention},ensure_ascii=False,indent=2),encoding='utf-8')
protocol={'source_sha256':source_sha,'training_errors':len(train),'fresh_dev':len(dev),'fresh_test':len(test),'only_second_core_trained':True,'router_frozen':True,'test_used_for_gradients_or_selection':False,'trainable_parameters':sum(p.numel() for p in core.parameters() if p.requires_grad),'max_steps':80,'baseline':baseline,'deployed':False}
(OUT/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')
params=[p for p in core.parameters() if p.requires_grad];optimizer=torch.optim.AdamW(params,lr=5e-5,weight_decay=.01)
best=baseline['dev_loss'];best_state=copy.deepcopy(core.state_dict());selected=0;history=[];started=time.monotonic()
for step in range(1,81):
    core.train();rows=rng.sample(train,3)+[rng.choice(retention)];value=loss(rows)
    if not torch.isfinite(value):raise RuntimeError('Nonfinite loss')
    optimizer.zero_grad(set_to_none=True);value.backward();torch.nn.utils.clip_grad_norm_(params,1);optimizer.step()
    if step%10==0:
        dl=assess(dev);rl=assess(retention);entry={'step':step,'dev_loss':dl,'retention_loss':rl,'seconds':round(time.monotonic()-started,1)};history.append(entry)
        if dl<best and rl<=baseline['retention_loss']*1.15:best=dl;best_state=copy.deepcopy(core.state_dict());selected=step
        (OUT/'history.json').write_text(json.dumps({'selected':selected,'history':history},indent=2),encoding='utf-8');print(json.dumps(entry),flush=True)
        if rl>baseline['retention_loss']*1.5:break
core.load_state_dict(best_state);model.eval()
assert fingerprint(model.cores[0])==first_sha and fingerprint(model.router)==router_sha
assert hashlib.sha256(path.read_bytes()).hexdigest()==source_sha
payload=model.checkpoint(cp,selected);payload['correction_experiment']={'trained_core':2,'original_checkpoint_sha256':source_sha,'deployed':False};torch.save(payload,OUT/'candidate.pt')
after={'dev_loss':assess(dev),'retention_loss':assess(retention),'test':generate(test),'retention':generate(retention)}
report={'selected_step':selected,'completed_steps':step,'first_core_unchanged':True,'router_unchanged':True,'source_checkpoint_unchanged':True,'baseline':baseline,'after':after,'summary':{name:{group:sum(r['exact'] for r in values[group]) for group in ['test','retention']} for name,values in [('before',baseline),('after',after)]},'deployed':False}
(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report['summary']),flush=True)
