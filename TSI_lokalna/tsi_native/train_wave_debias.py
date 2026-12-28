"""Matched training: identical batches and RNG, with or without 2/3/2 pulses."""
from pathlib import Path
import ast,copy,hashlib,json,random,re,sys,time,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;OUT=W/'wave-debias-v1';OUT.mkdir(exist_ok=True)
if (OUT/'history.json').exists():raise RuntimeError('Preserve completed run')
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
torch.set_num_threads(2)
source=W/'source-balance-v1/model.pt';cp=torch.load(source,weights_only=True)
models={name:restore_full_text(cp) for name in ['control','wave']};model=models['control'];tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_full_text.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('encode','batch','generate')],type_ignores=[]),'functions','exec'))
def swap(s):return s.replace('[S1]','[TMP]').replace('[S2]','[S1]').replace('[TMP]','[S2]')
def counterpart(row):return {**row,'prompt':swap(row['prompt']),'answer':swap(row['answer']),'expected_source':'S2' if row['expected_source']=='S1' else 'S1'}
def fact_pairs(rows):
    found=[]
    for row in rows:
        if row.get('kind')!='dialogue_grounded':continue
        match=re.search(r'\[S[12]\]:?\s*([^\n]+)',row['prompt'])
        if match and match[1] not in found:found.append(match[1])
    result=[]
    for i,target in enumerate(found):
        name=target.split(' ma ')[0]
        candidates=[s for s in found if not s.startswith(name+' ma ')]
        if not candidates:continue
        for j,foreign in enumerate(candidates[:3]):
            lines=[f'[S1] {target}',f'[S2] {foreign}']
            if (i+j)%2:lines.reverse()
            row={'kind':'dialogue_grounded','prompt':'Źródła:\n'+'\n'.join(lines)+f'\nPytanie: Co ma {name}?','answer':target+' [S1]','expected_source':'S1'}
            result.append(row)
    return result
data=json.loads((W/'curriculum.json').read_text(encoding='utf-8'))
train_facts=fact_pairs(data['train']);dev_facts=fact_pairs(data['dev'])[:4]
train_definitions=[r for r in data['train'] if r.get('kind')=='source_definition']
train_single=[r for r in data['train'] if r.get('kind')=='dialogue_grounded']
regular=[r for r in data['train'] if r.get('kind') not in ('dialogue_grounded','source_definition')]
dev_base=dev_facts+[r for r in data['dev'] if r.get('kind')=='source_definition'][:3]
dev=[v for r in dev_base for v in (r,counterpart(r))]
retention=data['retention']+[r for r in data['dev'] if r.get('kind') in ('missing_source','free_dialogue')][:5]
training=train_facts+train_definitions+train_single+regular
assert not {r['prompt'] for r in training}&{r['prompt'] for r in dev}
test=json.loads((W/'source-balance-v1/independent-test.json').read_text(encoding='utf-8'))['rows']
assert not {r['prompt'] for r in training+dev}&{r['prompt'] for r in test}
dataset={'train_base':training,'dev':dev,'retention':retention,'test':test}
(OUT/'dataset.json').write_text(json.dumps(dataset,ensure_ascii=False,indent=2),encoding='utf-8')
schedule=[];rng=random.Random(2026102107)
for step in range(1,81):
    if step%5==0:rows=[rng.choice(regular) for _ in range(4)]
    else:
        group=train_facts if step%3 else train_definitions
        if step%7==0:group=train_single
        rows=[]
        for _ in range(2):
            row=rng.choice(group);rows.extend((row,counterpart(row)))
    schedule.append(rows)
(OUT/'schedule.json').write_text(json.dumps(schedule,ensure_ascii=False,indent=2),encoding='utf-8')
wave_lengths=None;wave_enabled=False
def pulse_hook(module,args,x):
    if not wave_enabled:return x
    lengths=wave_lengths.to(device=x.device,dtype=x.dtype)
    t=torch.arange(x.shape[1],device=x.device,dtype=x.dtype)[None,:,None]
    centers=lengths[:,None,None].sub(1)*torch.tensor([1,2,4,5,6,8,9],device=x.device,dtype=x.dtype)[None,None,:]/10
    width=((lengths-1)/35).clamp_min(.35)[:,None,None]
    envelope=torch.exp(-.5*((t-centers)/width).square()).sum(-1)
    envelope=envelope*(torch.arange(x.shape[1],device=x.device)[None,:]<lengths[:,None])
    features=torch.arange(x.shape[-1],device=x.device,dtype=x.dtype)/x.shape[-1]
    return x+.2*x.detach().square().mean(-1,keepdim=True).sqrt()*envelope[:,:,None]*torch.sin(2*torch.pi*features)[None,None,:]
handle=models['wave'].to_h512_norm.register_forward_hook(pulse_hook)
def objective(rows):
    global wave_lengths
    packed=[(r,encode(r)) for r in rows];x,y,p,g,label=batch(packed);wave_lengths=p
    lp,selection=model(x,p,g)
    token_loss=F.nll_loss(lp.flatten(0,1),y.flatten(),ignore_index=-100,reduction='none').reshape_as(y)
    weights=(y!=-100).to(lp.dtype)
    for i,(row,encoded) in enumerate(packed):
        target=(' ' if row.get('kind') in ('source_definition','dialogue_grounded') else '')+row['answer']
        spans=[m.span() for m in re.finditer(r'\[S[12]\]',target)]
        for j,(a,z) in enumerate(tok.encode(target).offsets):
            if any(z>start and a<end for start,end in spans):weights[i,p[i]-1+j]=3.
    return (token_loss*weights).sum()/weights.sum()+.5*F.cross_entropy(selection,label)
@torch.inference_mode()
def assess(rows):
    model.eval();return sum(float(objective(rows[i:i+4]))*len(rows[i:i+4]) for i in range(0,len(rows),4))/len(rows)
optimizers={name:torch.optim.AdamW([{'params':m.base.parameters(),'lr':.00005},{'params':[p for n,p in m.named_parameters() if not n.startswith('base.') and p.requires_grad],'lr':.00015}],weight_decay=.01) for name,m in models.items()}
model=models['control'];baseline={'dev':assess(dev),'retention':assess(retention)}
best={name:baseline['dev'] for name in models};selected={name:0 for name in models};history=[]
for name in models:torch.save(cp,OUT/(name+'.pt'))
print(json.dumps({'baseline':baseline,'train_two_source_facts':len(train_facts),'dev':len(dev),'test':len(test),'matched_steps':80}),flush=True)
started=time.perf_counter()
for step,rows in enumerate(schedule,1):
    for name in ['control','wave']:
        model=models[name];model.train();wave_enabled=name=='wave';torch.manual_seed(2026102107+step)
        value=objective(rows)
        if not torch.isfinite(value):raise RuntimeError('Nonfinite loss')
        optimizer=optimizers[name];optimizer.zero_grad(set_to_none=True);value.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1);optimizer.step()
    if step%20==0:
        wave_enabled=False;entry={'step':step,'seconds':round(time.perf_counter()-started,1),'arms':{}}
        for name in models:
            model=models[name];score=assess(dev);ret=assess(retention)
            entry['arms'][name]={'dev_loss_without_wave':score,'retention_loss_without_wave':ret}
            if score<best[name] and ret<=baseline['retention']*1.15:
                best[name]=score;selected[name]=step;torch.save({**cp,'weights':copy.deepcopy(model.state_dict()),'step':step},OUT/(name+'.pt'))
        history.append(entry)
        (OUT/'history.json').write_text(json.dumps({'baseline':baseline,'selected':selected,'history':history},indent=2),encoding='utf-8')
        print(json.dumps(entry),flush=True)
        if any(v['retention_loss_without_wave']>baseline['retention']*1.5 for v in entry['arms'].values()):break
wave_enabled=False;handle.remove()
(OUT/'TRAINING_DONE.json').write_text(json.dumps({'selected':selected,'steps':step,'wave_disabled_for_evaluation':True,'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest()},indent=2),encoding='utf-8')
print('Training done; checkpoints frozen; wave disabled.',flush=True)
