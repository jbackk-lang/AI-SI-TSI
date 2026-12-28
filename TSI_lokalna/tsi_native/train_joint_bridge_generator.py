"""Joint native generator/role-bridge correction, with frozen dual input cores."""
from pathlib import Path
import sys,json,copy,random,time,hashlib,re
import torch
from torch.nn import functional as F
from tokenizers import Tokenizer
W=Path(__file__).resolve().parent
DIRECT='--direct' in sys.argv
SEMANTIC='--semantic' in sys.argv
from fact_answer_rubric import correct_answer
sys.path.append((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from native_generator import Generator
from prefix_role_bridge import PrefixRoleBridge
R=W/(('direct-cross-decoder-20261023-v2' if SEMANTIC else 'direct-cross-decoder-20261023-v1') if DIRECT else 'joint-bridge-generator-20261023-v2');R.mkdir(exist_ok=True)
if (R/'protocol.json').exists():raise RuntimeError('Preserve existing run')
torch.set_num_threads(1);torch.manual_seed(202610231);rng=random.Random(202610231)
started=time.monotonic()
def write(name,value):
    path=R/name;temp=path.with_suffix(path.suffix+'.tmp')
    temp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(path)
def progress(phase,**values):
    value={'phase':phase,'seconds':round(time.monotonic()-started,1),**values}
    write('status.json',value);print(json.dumps(value,ensure_ascii=False),flush=True)
source_path=W/'joint-rehearsal-protected-v1/candidate.pt'
native_path=W/'relational-binding-20261023-v3/candidate.pt'
source_cp=torch.load(source_path,weights_only=True,map_location='cpu')
source=restore_joint(source_cp).eval();source.coupling_enabled=False
for p in source.parameters():p.requires_grad_(False)
cp=torch.load(native_path,weights_only=True,map_location='cpu')
if DIRECT:
    from cross_attention_decoder import CrossAttentionDecoder
    generator=CrossAttentionDecoder(context_width=source.config['width'],**cp['config'])
    loaded=generator.load_state_dict(cp['weights'],strict=False)
    assert not loaded.unexpected_keys and all(k.startswith(('cross_attention.','cross_norm.','cross_gate')) for k in loaded.missing_keys)
else:
    generator=Generator(**cp['config']);generator.load_state_dict(cp['weights'])
for p in generator.parameters():p.requires_grad_(True)
teacher=Generator(**cp['config']);teacher.load_state_dict(cp['weights']);teacher.eval()
for p in teacher.parameters():p.requires_grad_(False)
tok=Tokenizer.from_str(cp['tokenizer_json']);source_tok=source._tokenizer
special=[tok.token_to_id(v) for v in ['[BOS]','[USER]','[ASSISTANT]','[EOS]']]
bos,user,assistant,eos=special
bridge_config={'width':cp['config']['width'],'context_width':source.config['width'],'inner':64}
bridge=PrefixRoleBridge(**bridge_config)
bridge_cp=torch.load(W/'prefix-role-bridge-20261023-v3-native/candidate.pt',weights_only=True,map_location='cpu')
bridge.load_state_dict(bridge_cp['weights'])
with torch.no_grad():bridge.output.weight.zero_()
def pack(text):return [bos,user]+tok.encode(text).ids+[assistant]
def spack(text):return [source_tok.token_to_id('[BOS]'),source_tok.token_to_id('[USER]')]+source_tok.encode(text).ids+[source_tok.token_to_id('[ASSISTANT]')]
names=[('Ola','Oli'),('Jan','Jana'),('Ania','Ani'),('Tomek','Tomka')]
colors=['czerwony','niebieski','zielony','żółty']
train=[]
for i,(name,gen) in enumerate(names):
    other,other_gen=names[(i+1)%len(names)]
    for j,color in enumerate(colors):
        alternative=colors[(j+1)%len(colors)]
        for hour in [7,8,10,11,14,18,21]:
            source_text=f'{name} ma {color} plecak, a {other} {alternative}. Spotkanie rozpocznie się o {hour}.'
            train.append(dict(prompt=source_text+f' Jakiego koloru jest plecak {gen}?',answer=f'Plecak {gen} jest {color}.',wrong=f'Plecak {gen} jest {alternative}.',roles={'entity':name,'value':color}))
            train.append(dict(prompt=source_text+f' Jaki kolor ma plecak {other_gen}?',answer=f'Plecak {other_gen} jest {alternative}.',wrong=f'Plecak {other_gen} jest {color}.',roles={'entity':other,'value':alternative}))
            train.append(dict(prompt=source_text+' O której rozpocznie się spotkanie?',answer=f'Spotkanie jest o {hour}.',wrong=f'Spotkanie jest o {str(hour)*3}.',roles={'current':str(hour)}))
for old,new in [(7,18),(18,7),(9,19),(19,9),(11,16),(16,11),(8,21),(21,8)]:
    for template in [f'Spotkanie było zaplanowane na {old}, ale zmieniono godzinę na {new}.',f'Stara godzina spotkania to {old}, a nowa to {new}.',f'Najpierw ustalono godzinę {old}. Poprawka: spotkanie będzie o {new}.']:
        train.extend([dict(prompt=template+' O której jest teraz spotkanie?',answer=f'Spotkanie jest o {new}.',wrong=f'Spotkanie jest o {old}.',roles={'current':str(new),'previous':str(old)}),dict(prompt=template+' Która godzina była podana wcześniej?',answer=f'Poprzednia godzina to {old}.',wrong=f'Poprzednia godzina to {new}.',roles={'current':str(new),'previous':str(old)})])
# Repair known failures openly; these are teaching examples, not held-out tests.
known=json.loads((W/'prefix-role-bridge-20261023-v3-native/dataset.json').read_text(encoding='utf-8'))['development']
train+=known
dev=[];test=[]
for split,people,hours in [(dev,[('Igor','Igora'),('Kasia','Kasi')],[12,17]),(test,[('Sara','Sary'),('Leon','Leona')],[13,20])]:
    for (name,gen),hour in zip(people,hours):
        for color in ['zielony','niebieski']:
            text=f'{name} ma {color} plecak. Zebranie zaczyna się o {hour}.'
            split.extend([dict(prompt=text+f' Podaj kolor plecaka {gen}.',answer=f'Plecak {gen} jest {color}.'),dict(prompt=text+' Podaj godzinę zebrania.',answer=f'Spotkanie jest o {hour}.')])
    for old,new in ([(12,17),(17,12)] if split is dev else [(13,20),(20,13)]):
        text=f'Zebranie miało być o {old}, lecz zostało przesunięte na {new}.'
        split.extend([dict(prompt=text+' Podaj aktualną godzinę spotkania.',answer=f'Spotkanie jest o {new}.'),dict(prompt=text+' Podaj poprzednią godzinę.',answer=f'Poprzednia godzina to {old}.')])
memory=json.loads((W/'relational-binding-20261023-v3/evaluation-235.json').read_text(encoding='utf-8'))['memory']
language_guard=[{'prompt':r['prompt'],'answer':r['answer'],'guard_kind':'language'} for r in memory]
prior=json.loads((W/'relational-binding-20261023-v3/evaluation-235.json').read_text(encoding='utf-8'))['outputs']
fact_guard=[]
for r in prior:
    if not r['correct'] or 'Poprzednia godzina' in r['generated']:continue
    if len(fact_guard)>=8:break
    fact_guard.append({'prompt':r['prompt'],'answer':r['generated'],'guard_kind':'facts'})
guard=language_guard+fact_guard
legacy=[{'prompt':r['prompt'],'answer':r['expected']} for r in json.loads((W/'open-dialogue-2026-10-21/generalization-2026-10-22-v1/report.json').read_text(encoding='utf-8'))['final_outputs'] if r['error']==0]
assert not ({r['prompt'] for r in train+guard+legacy}&{r['prompt'] for r in dev+test})
write('dataset.json',{'train':train,'development':dev,'held_out':test,'guard':guard,'legacy_replay':legacy,'known_failures_used_as_training':known})
protocol={'architecture':'Frozen dual prefix analyzers -> learned role bridge -> trainable own native generator. One output stream.','input_analyzers_frozen':True,'generator_trainable':True,'bridge_trainable':True,'generator_parameters':sum(p.numel() for p in generator.parameters()),'bridge_parameters':sum(p.numel() for p in bridge.parameters()),'training_rows':len(train),'development_rows':len(dev),'held_out_rows':len(test),'protected_language':len(language_guard),'protected_facts':len(fact_guard),'legacy_replay_rows':len(legacy),'objective':'Whole-answer CE, role alignment, contrastive wrong-fact penalty and KL to frozen pre-training teacher on replay.','selection':'Development full answers with EOS; every protected answer must remain exact. Held-out examples never drive optimization or checkpoint selection.','rollback':'Generator + bridge + Adam state + Torch RNG + sampling RNG; then halve learning rates.','max_steps':120,'max_training_seconds':600,'evaluation_steps':[40,80,120],'deployed':False}
write('protocol.json',protocol);progress('loading_completed',protocol=protocol)
if DIRECT:
    protocol.update(architecture='Frozen two input encoders -> full token memory -> cross-attention inside one trainable decoder. No standalone adapter or four-slot compression.',bridge_trainable=False,bridge_parameters=0,new_cross_attention_parameters=sum(p.numel() for n,p in generator.named_parameters() if n.startswith(('cross_attention.','cross_norm.','cross_gate'))),cross_attention_context_width=source.config['width'],decoder_width=cp['config']['width'])
    write('protocol.json',protocol)
if SEMANTIC:
    protocol.update(selection='Complete-answer evaluation allowing declared equivalent factual phrasings, preserving owner, value and current/previous time roles; exact fallback for historical prose. All protected answers must remain correct.',scoring_module='fact_answer_rubric.py',comparison='Older strict-equality runs retained separately; scores are not directly comparable without rescoring.')
    write('protocol.json',protocol)
@torch.no_grad()
def context(row):
    ids=spack(row['prompt']);n=len(ids)
    if n>=source.config['context']:raise ValueError('Source context overflow')
    x=torch.tensor([ids]);p=torch.tensor([n]);g=torch.zeros_like(x)
    first=source.cores[0].represent(x,p,g)[1].detach().clone()
    second=source.cores[1].represent(x,p,g)[1].detach().clone()
    mask=torch.ones(1,n,dtype=torch.bool);mask[:,:2]=False;mask[:,-1]=False
    target=torch.zeros(1,4,2*n);enc=source_tok.encode(row['prompt'])
    for role,value in row.get('roles',{}).items():
        start=row['prompt'].find(value)
        for i,(a,b) in enumerate(enc.offsets):
            if b>start and a<start+len(value):target[0,bridge.roles.index(role),i+2]=target[0,bridge.roles.index(role),n+i+2]=1
    return first,second,mask,target
def tensors(row,wrong=False):
    ids=pack(row['prompt']);target=tok.encode(row['wrong'] if wrong else row['answer']).ids+[eos]
    if len(ids)+len(target)>cp['config']['context']:raise ValueError('Output context overflow')
    return torch.tensor([ids+target[:-1]]),torch.tensor([[-100]*(len(ids)-1)+target])
context_cache={}
def get_context(row):
    key=row['prompt']
    if key not in context_cache:context_cache[key]=context(row)
    return context_cache[key]
@torch.inference_mode()
def generate(row):
    generator.eval();bridge.eval();ids=pack(row['prompt']);prefix=len(ids)
    first,second,mask,_=get_context(row)
    slots,_=bridge.encode(first,second,mask) if not DIRECT else (None,None)
    memory=torch.cat([first,second],1);padding=~torch.cat([mask,mask],1)
    output=[];ended=False
    for _ in range(min(160,cp['config']['context']-prefix)):
        if DIRECT:logits=generator(torch.tensor([ids]),memory,padding)
        else:
            h=generator.encode(torch.tensor([ids]));logits=generator.output(bridge.decode(h,slots))
        token=int(logits[0,-1].argmax())
        if token==eos:ended=True;break
        output.append(token);ids.append(token)
    answer=tok.decode(output)
    exact=answer.strip()==row['answer'].strip() and ended
    return {**row,'generated':answer,'exact':exact,'correct':correct_answer(row,answer,ended) if SEMANTIC else exact,'ended':ended}
def evaluate(rows,label):
    values=[]
    for i,row in enumerate(rows):
        values.append(generate(row));progress('evaluate',label=label,completed=i+1,total=len(rows))
    return values
# Build cached analysis tensors outside inference_mode so autograd can save them.
progress('cache_analysis',rows=len(train)+len(guard)+len(legacy)+len(dev)+len(test))
all_rows=train+guard+legacy+dev+test
cache_path=R/'analysis-cache.pt'
if DIRECT:cache_path=W/'joint-bridge-generator-20261023-v2/analysis-cache.pt'
if cache_path.exists():context_cache=torch.load(cache_path,weights_only=True,map_location='cpu')
for index,row in enumerate(all_rows,1):
    get_context(row)
    if index%25==0:progress('cache_analysis',completed=index,total=len(all_rows))
if not DIRECT:torch.save(context_cache,cache_path)
if DIRECT:
    prior=json.loads((W/'joint-bridge-generator-20261023-v2/baseline.json').read_text(encoding='utf-8'))
    generator.eval()
    with torch.no_grad():
        for row in guard:
            x,_=tensors(row);first,second,mask,_=get_context(row)
            actual=generator(x,torch.cat([first,second],1),~torch.cat([mask,mask],1))
            assert torch.equal(actual,teacher(x)),'Direct connection must initially preserve the decoder exactly'
    baseline_guard=prior['guard'];baseline_dev=prior['development'];baseline_test=prior['held_out'];baseline_known=prior['known_failures']
    progress('neutral_connection_verified',guard_sequences=len(guard),maximum_logit_difference=0)
else:
    baseline_guard=evaluate(guard,'baseline_guard')
    write('baseline-guard.json',baseline_guard)
    assert all(r['exact'] for r in baseline_guard),'Protected baseline already differs; do not weaken guard silently'
    baseline_dev=evaluate(dev,'baseline_development')
    baseline_test=evaluate(test,'baseline_held_out')
    baseline_known=evaluate(known,'baseline_known_failures')
write('baseline.json',{'guard':baseline_guard,'development':baseline_dev,'held_out':baseline_test,'known_failures':baseline_known})
for rows in [baseline_guard,baseline_dev,baseline_test,baseline_known]:
    for row in rows:row['correct']=correct_answer(row,row['generated'],row['ended']) if SEMANTIC else row['exact']
write('baseline.json',{'guard':baseline_guard,'development':baseline_dev,'held_out':baseline_test,'known_failures':baseline_known})
teacher_cache={}
@torch.no_grad()
def teacher_probs(row):
    key=row['prompt']
    if key not in teacher_cache:
        x,y=tensors(row);teacher_cache[key]=teacher(x)[y.ne(-100)].softmax(-1).detach().clone()
    return teacher_cache[key]
params=list(generator.parameters())+([] if DIRECT else list(bridge.parameters()))
if DIRECT:
    extra=[p for n,p in generator.named_parameters() if n.startswith(('cross_attention.','cross_norm.','cross_gate'))];extra_ids={id(p) for p in extra}
    groups=[{'params':[p for p in generator.parameters() if id(p) not in extra_ids],'lr':2e-5},{'params':extra,'lr':3e-4}]
else:groups=[{'params':generator.parameters(),'lr':2e-5},{'params':bridge.parameters(),'lr':3e-4}]
optimizer=torch.optim.AdamW(groups,weight_decay=.01)
def state():return {'generator':copy.deepcopy(generator.state_dict()),'bridge':None if DIRECT else copy.deepcopy(bridge.state_dict()),'optimizer':copy.deepcopy(optimizer.state_dict()),'torch_rng':torch.get_rng_state().clone(),'sample_rng':rng.getstate()}
best=state();best_score=sum(r['correct'] for r in baseline_dev);selected_step=0;history=[]
def objective(row,replay=False):
    first,second,mask,role_target=get_context(row)
    slots,attention=bridge.encode(first,second,mask) if not DIRECT else (None,None)
    memory=torch.cat([first,second],1);padding=~torch.cat([mask,mask],1)
    x,y=tensors(row)
    logits=generator(x,memory,padding) if DIRECT else generator.output(bridge.decode(generator.encode(x),slots))
    gold=F.cross_entropy(logits.flatten(0,1),y.flatten(),ignore_index=-100)
    loss=gold
    totals=role_target.sum(-1,keepdim=True);valid=totals.squeeze(-1)>0
    if not DIRECT and valid.any():loss=loss+.03*(-(role_target/totals.clamp_min(1)*attention.clamp_min(1e-9).log()).sum(-1))[valid].mean()
    if replay:
        target=teacher_probs(row)
        loss=loss+.5*F.kl_div(logits[y.ne(-100)].log_softmax(-1),target,reduction='batchmean')
    elif row.get('wrong'):
        wx,wy=tensors(row,True)
        wrong_logits=generator(wx,memory,padding) if DIRECT else generator.output(bridge.decode(generator.encode(wx),slots))
        wrong=F.cross_entropy(wrong_logits.flatten(0,1),wy.flatten(),ignore_index=-100)
        loss=loss+.15*F.relu(.2+gold-wrong)
    return loss
progress('training_started',development_correct=best_score,guard_correct=len(guard))
training_start=time.monotonic()
for step in range(1,121):
    generator.train();bridge.train();optimizer.zero_grad(set_to_none=True)
    batch=[(rng.choice(known),False),(rng.choice(train),False),(rng.choice(guard),True),(rng.choice(legacy),True)]
    value=sum(objective(r,replay) for r,replay in batch)/len(batch)
    if not torch.isfinite(value):raise RuntimeError('Nonfinite objective; last accepted weights preserved')
    value.backward();torch.nn.utils.clip_grad_norm_(params,1,error_if_nonfinite=True);optimizer.step()
    if step%10==0:progress('train',step=step,loss=float(value.detach()))
    if step in (40,80,120) or time.monotonic()-training_start>=600:
        observed=evaluate(dev,f'development_{step}');retention=evaluate(guard,f'guard_{step}')
        score=sum(r['correct'] for r in observed);kept=sum(r['correct'] for r in retention)
        accepted=score>=best_score and kept==len(guard)
        event={'step':step,'development_correct':score,'development_total':len(dev),'guard_correct':kept,'guard_total':len(guard),'accepted':accepted}
        history.append(event);write(f'evaluation-{step}.json',{'summary':event,'development':observed,'guard':retention});progress('selection',**event)
        if accepted:best=state();best_score=score;selected_step=step
        else:
            generator.load_state_dict(best['generator'])
            if not DIRECT:bridge.load_state_dict(best['bridge'])
            optimizer.load_state_dict(best['optimizer']);torch.set_rng_state(best['torch_rng']);rng.setstate(best['sample_rng'])
            for group in optimizer.param_groups:group['lr']*=.5
        # Save a complete, restartable accepted candidate at every checkpoint.
        torch.save({'format':'tsi_direct_cross_decoder_v1' if DIRECT else 'tsi_joint_prefix_bridge_generator_v1','generator_config':cp['config'],'cross_attention_context_width':source.config['width'] if DIRECT else None,'tokenizer_json':cp['tokenizer_json'],'generator_weights':best['generator'],'bridge_config':None if DIRECT else bridge_config,'bridge_weights':best['bridge'],'optimizer':best['optimizer'],'torch_rng':best['torch_rng'],'sample_rng':best['sample_rng'],'selected_step':selected_step,'source_checkpoint_sha256':hashlib.sha256(source_path.read_bytes()).hexdigest(),'native_parent_sha256':hashlib.sha256(native_path.read_bytes()).hexdigest()},R/'candidate.tmp')
        (R/'candidate.tmp').replace(R/'candidate.pt')
        if time.monotonic()-training_start>=600:break
generator.load_state_dict(best['generator'])
if not DIRECT:bridge.load_state_dict(best['bridge'])
after_dev=evaluate(dev,'final_development');after_guard=evaluate(guard,'final_guard');after_test=evaluate(test,'final_held_out');after_known=evaluate(known,'final_known_failures')
summary=lambda rows:{'correct':sum(r['correct'] for r in rows),'exact':sum(r['exact'] for r in rows),'total':len(rows)}
before={'development':summary(baseline_dev),'guard':summary(baseline_guard),'held_out':summary(baseline_test),'known_failures':summary(baseline_known)}
after={'development':summary(after_dev),'guard':summary(after_guard),'held_out':summary(after_test),'known_failures':summary(after_known)}
improved=after['held_out']['correct']>before['held_out']['correct'] and after['development']['correct']>before['development']['correct'] and after['guard']['correct']==len(guard)
report={'protocol':protocol,'before':before,'after':after,'history':history,'selected_step':selected_step,'candidate_for_application_qualification':improved,'deployed':False,'outputs':{'development':after_dev,'guard':after_guard,'held_out':after_test,'known_failures':after_known},'scope':'Small explicit source-fact correction and historical replay. Exact complete-answer scores; valid alternative phrasings may score as nonexact. No claim of broad conversational readiness.'}
write('report.json',report);progress('completed',before=before,after=after,candidate_for_application_qualification=improved,deployed=False)
