from pathlib import Path
import copy,json,random,time,hashlib,sys
sys.path.append((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
import torch
from torch.nn import functional as F
from joint_core import restore_joint
from dialogue_readout import DialogueReadout
from prefix_role_bridge import PrefixRoleBridge

W=Path(__file__).resolve().parent
NATIVE='--native-output' in sys.argv
R=W/('prefix-role-bridge-20261023-v3-native' if NATIVE else 'prefix-role-bridge-20261023-v2');R.mkdir(exist_ok=True)
if (R/'protocol.json').exists():raise RuntimeError('Preserve previous run')
torch.set_num_threads(1);torch.manual_seed(20261023);rng=random.Random(20261023)
start=time.monotonic()
def save(name,value):
    (R/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
def progress(phase,**extra):
    value={'phase':phase,'elapsed':round(time.monotonic()-start,1),**extra}
    save('status.json',value);print(json.dumps(value,ensure_ascii=False),flush=True)
cp=torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu')
model=restore_joint(cp).eval()
for p in model.parameters():p.requires_grad_(False)
hc=torch.load(W/'open-dialogue-2026-10-21/generalization-2026-10-22-v1/candidate.pt',weights_only=True,map_location='cpu')
head=DialogueReadout(hc['width'],hc['vocab'],model.cores[1].base.output.weight)
head.load_state_dict(hc['weights']);head.eval()
for p in head.parameters():p.requires_grad_(False)
source_tok=model._tokenizer
native=None
if NATIVE:
    from native_generator import Generator
    from tokenizers import Tokenizer
    native_cp=torch.load(W/'relational-binding-20261023-v3/candidate.pt',weights_only=True,map_location='cpu')
    native=Generator(**native_cp['config']);native.load_state_dict(native_cp['weights']);native.eval()
    for parameter in native.parameters():parameter.requires_grad_(False)
tok=Tokenizer.from_str(native_cp['tokenizer_json']) if NATIVE else source_tok
bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[BOS]','[USER]','[ASSISTANT]','[EOS]']]
output_width=native_cp['config']['width'] if NATIVE else hc['width']
bridge=PrefixRoleBridge(output_width,context_width=hc['width'])
def pack(prompt):return [bos,user]+tok.encode(prompt).ids+[assistant]
def source_pack(prompt):return [source_tok.token_to_id('[BOS]'),source_tok.token_to_id('[USER]')]+source_tok.encode(prompt).ids+[source_tok.token_to_id('[ASSISTANT]')]
def output_hidden(ids,prefix):
    return native.encode(torch.tensor([ids])) if NATIVE else represent(ids,prefix,1)
def readout(h):return native.output(h) if NATIVE else head(h)
def represent(ids,prefix,branch):
    x=torch.tensor([ids]);g=torch.zeros_like(x)
    return model.cores[branch].represent(x,torch.tensor([prefix]),g)[1]

def facts(name,gen,color,hour):
    source=f'{name} ma {color} plecak. Spotkanie jest o {hour}.'
    return [dict(prompt=source+f' Jakiego koloru jest plecak {gen}?',answer=f'Plecak {gen} jest {color}.',roles={'entity':name,'value':color}),dict(prompt=source+' O której jest spotkanie?',answer=f'Spotkanie jest o {hour}.',roles={'current':str(hour)})]
train=[]
for name,gen in [('Ola','Oli'),('Jan','Jana'),('Ania','Ani')]:
    for color in ['niebieski','czerwony','zielony','żółty']:
        for hour in [8,10,14]:train+=facts(name,gen,color,hour)
for old,new in [(8,14),(14,8),(10,18),(18,10)]:
    text=f'Spotkanie było o {old}. Zmieniono godzinę na {new}.'
    train.extend([dict(prompt=text+' O której jest teraz spotkanie?',answer=f'Spotkanie jest o {new}.',roles={'current':str(new),'previous':str(old)}),dict(prompt=text+' Która godzina była wcześniej?',answer=f'Poprzednia godzina to {old}.',roles={'current':str(new),'previous':str(old)})])
for a,ga,ca,b,gb,cb in [('Ola','Oli','niebieski','Jan','Jana','zielony'),('Jan','Jana','czerwony','Ania','Ani','żółty')]:
    text=f'{a} ma {ca} plecak. {b} ma {cb} plecak.'
    for name,gen,color in [(a,ga,ca),(b,gb,cb)]:train.append(dict(prompt=text+f' Jaki kolor ma plecak {gen}?',answer=f'Plecak {gen} jest {color}.',roles={'entity':name,'value':color}))
dev=facts('Igor','Igora','zielony',11)+facts('Tomek','Tomka','czerwony',17)
dev += [dict(prompt='Spotkanie było o 7. Zmieniono godzinę na 16. O której jest teraz spotkanie?',answer='Spotkanie jest o 16.'),dict(prompt='Spotkanie było o 16. Zmieniono godzinę na 7. Która godzina była wcześniej?',answer='Poprzednia godzina to 16.')]
test=facts('Ewa','Ewy','żółty',9)+facts('Piotr','Piotra','niebieski',19)
test += [dict(prompt='Spotkanie było o 9. Zmieniono godzinę na 19. O której jest teraz spotkanie?',answer='Spotkanie jest o 19.'),dict(prompt='Spotkanie było o 19. Zmieniono godzinę na 9. O której jest teraz spotkanie?',answer='Spotkanie jest o 9.'),dict(prompt='Ewa ma żółty plecak. Piotr ma niebieski plecak. Jaki kolor ma plecak Piotra?',answer='Plecak Piotra jest niebieski.'),dict(prompt='Ewa ma żółty plecak. Piotr ma niebieski plecak. Jaki kolor ma plecak Ewy?',answer='Plecak Ewy jest żółty.')]
legacy=[{'prompt':r['prompt'],'answer':r['expected']} for r in json.loads((W/'open-dialogue-2026-10-21/generalization-2026-10-22-v1/report.json').read_text(encoding='utf-8'))['final_outputs'] if r['error']==0][:8]
if NATIVE:
    legacy=[{'prompt':r['prompt'],'answer':r['answer']} for r in json.loads((W/'relational-binding-20261023-v3/evaluation-235.json').read_text(encoding='utf-8'))['memory']]
    dev=[dict(prompt='Ania ma czerwony plecak. Spotkanie rozpocznie się o 11. O której rozpocznie się spotkanie?',answer='Spotkanie jest o 11.'),dict(prompt='Ania ma czerwony plecak, a Jan zielony. Spotkanie jest o 18. Jakiego koloru jest plecak Jana?',answer='Plecak Jana jest zielony.'),dict(prompt='Spotkanie było zaplanowane na 19, ale zmieniono godzinę na 9. Ola ma niebieski plecak. O której jest teraz spotkanie?',answer='Spotkanie jest o 9.'),dict(prompt='Ola ma niebieski plecak, a spotkanie zaczyna się o 10. Podaj godzinę spotkania.',answer='Spotkanie jest o 10.')]+facts('Igor','Igora','zielony',11)
assert not ({r['prompt'] for r in train}&{r['prompt'] for r in dev+test})
save('dataset.json',{'train':train,'development':dev,'test':test,'legacy_guard':legacy})
protocol={'architecture':'Both cores encode the same input prefix once. Four learned role slots feed a single core-two decoder/readout. Core one never sees generated answer tokens.','frozen_base_cores':True,'frozen_output_readout':True,'trainable_parameters':sum(p.numel() for p in bridge.parameters()),'roles':list(bridge.roles),'selection':'Whole generated answers on development plus no loss of initially correct legacy guard replies. Test evaluated once after selection.','max_train_steps':180,'max_training_seconds':360,'test_used_for_training_or_selection':False,'deployment':'Only after positive complete-answer comparison and retention guard; otherwise keep current single-half runtime.','deployed':False}
if NATIVE:protocol.update(architecture='Both preserved cores encode the input prefix; a learned role bridge conditions the frozen newer standalone native generator. Exactly one output generator. Separate tokenizer interfaces are retained.',comparison='Newer native generator alone versus the same generator with two-core prefix role bridge; distinct from the preceding three-arm old-readout comparison.',native_checkpoint='relational-binding-20261023-v3',decoder_is_core_two=False)
save('protocol.json',protocol)
@torch.inference_mode()
def generate(row,mode,budget=100):
    ids=pack(row['prompt']);prefix=len(ids)
    if prefix>=model.config['context']:raise ValueError('Context too long')
    model.coupling_enabled=False
    slots=None
    if mode=='bridge':
        source_ids=source_pack(row['prompt']);source_prefix=len(source_ids)
        first=represent(source_ids,source_prefix,0);second=represent(source_ids,source_prefix,1)
        mask=torch.ones(1,source_prefix,dtype=torch.bool);mask[:,:2]=False;mask[:,-1]=False
        slots,_=bridge.encode(first,second,mask)
    model.coupling_enabled=mode=='dual'
    output=[];ended=False
    for _ in range(min(budget,model.config['context']-prefix)):
        h=output_hidden(ids,prefix)
        if slots is not None:h=bridge.decode(h,slots)
        token=int(readout(h)[0,-1].argmax())
        if token==eos:ended=True;break
        output.append(token);ids.append(token)
    value=tok.decode(output)
    return {**row,'generated':value,'exact':value.strip()==row['answer'].strip() and ended,'ended':ended}
def evaluate(rows,mode):
    bridge.eval();values=[]
    for i,row in enumerate(rows):
        values.append(generate(row,mode));progress('evaluate',mode=mode,completed=i+1,total=len(rows))
    return values
baseline_guard=evaluate(legacy,'single')
guard=[r for r,b in zip(legacy,baseline_guard) if b['exact']]
if not guard:raise RuntimeError('No valid retention guard')
baseline=evaluate(dev,'single');baseline_score=sum(r['exact'] for r in baseline)
save('baseline.json',{'development':baseline,'legacy_guard':baseline_guard})
progress('cache',rows=len(train)+len(guard))
@torch.no_grad()
def cached(row):
    ids=pack(row['prompt']);prefix=len(ids);target=tok.encode(row['answer']).ids+[eos]
    model.coupling_enabled=False
    source_ids=source_pack(row['prompt']);source_prefix=len(source_ids)
    first=represent(source_ids,source_prefix,0).detach();second=represent(source_ids,source_prefix,1).detach()
    h=output_hidden(ids+target[:-1],prefix).detach()
    labels=torch.tensor([[-100]*(prefix-1)+target])
    mask=torch.ones(1,source_prefix,dtype=torch.bool);mask[:,:2]=False;mask[:,-1]=False
    role_target=torch.zeros(1,4,2*source_prefix)
    enc=source_tok.encode(row['prompt'])
    for role,value in row.get('roles',{}).items():
        offset=row['prompt'].find(value)
        if offset<0:raise ValueError('Missing supervised role span')
        positions=[i+2 for i,(a,b) in enumerate(enc.offsets) if b>offset and a<offset+len(value)]
        for position in positions:role_target[0,bridge.roles.index(role),position]=1;role_target[0,bridge.roles.index(role),source_prefix+position]=1
    return first,second,h,labels,mask,role_target
cache=[cached(r) for r in train];anchor_cache=[cached(r) for r in guard]
optimizer=torch.optim.AdamW(bridge.parameters(),lr=.0005,weight_decay=.01)
best=copy.deepcopy(bridge.state_dict());best_score=baseline_score;best_step=0;history=[]
training_start=time.monotonic()
for step in range(1,181):
    bridge.train();optimizer.zero_grad(set_to_none=True);loss=0
    batch=rng.sample(cache,2)+rng.sample(anchor_cache,min(2,len(anchor_cache)))
    for first,second,h,labels,mask,role_target in batch:
        slots,attention=bridge.encode(first,second,mask)
        logits=readout(bridge.decode(h,slots))
        value=F.cross_entropy(logits.flatten(0,1),labels.flatten(),ignore_index=-100)
        normalizer=role_target.sum(-1,keepdim=True);valid=normalizer.squeeze(-1)>0
        if valid.any():value=value+.1*(-(role_target/normalizer.clamp_min(1)*attention.clamp_min(1e-9).log()).sum(-1))[valid].mean()
        loss=loss+value/len(batch)
    if not torch.isfinite(loss):raise RuntimeError('Nonfinite bridge objective')
    loss.backward();torch.nn.utils.clip_grad_norm_(bridge.parameters(),1);optimizer.step()
    if step%10==0:progress('train',step=step,loss=float(loss.detach()))
    if step in (60,120,180) or time.monotonic()-training_start>=360:
        observed=evaluate(dev,'bridge');retention=evaluate(guard,'bridge')
        score=sum(r['exact'] for r in observed);kept=all(r['exact'] for r in retention)
        accepted=kept and score>=best_score
        history.append({'step':step,'development_correct':score,'legacy_correct':sum(r['exact'] for r in retention),'accepted':accepted})
        save(f'evaluation-{step}.json',{'development':observed,'legacy':retention})
        if accepted:best=copy.deepcopy(bridge.state_dict());best_score=score;best_step=step
        else:bridge.load_state_dict(best);optimizer=torch.optim.AdamW(bridge.parameters(),lr=.00025,weight_decay=.01)
        if time.monotonic()-training_start>=360:break
bridge.load_state_dict(best);bridge.eval()
torch.save({'format':'tsi_prefix_role_bridge_v1','width':hc['width'],'weights':bridge.state_dict(),'step':best_step,'base_sha256':hashlib.sha256((W/'joint-rehearsal-protected-v1/candidate.pt').read_bytes()).hexdigest(),'output_sha256':hashlib.sha256((W/'open-dialogue-2026-10-21/generalization-2026-10-22-v1/candidate.pt').read_bytes()).hexdigest()},R/'candidate.pt')
results={}
for mode in (['single','bridge'] if NATIVE else ['single','dual','bridge']):
    outputs=evaluate(test+guard,mode)
    results[mode]={'test_correct':sum(r['exact'] for r in outputs[:len(test)]),'test_total':len(test),'legacy_correct':sum(r['exact'] for r in outputs[len(test):]),'legacy_total':len(guard),'outputs':outputs}
    save('comparison-partial.json',results)
better=results['bridge']['test_correct']>max(v['test_correct'] for k,v in results.items() if k!='bridge') and results['bridge']['legacy_correct']==len(guard) and best_score>baseline_score
report={'protocol':protocol,'selected_step':best_step,'development_before':baseline_score,'development_selected':best_score,'development_total':len(dev),'history':history,'results':results,'candidate_for_deployment':better,'deployed':False,'scope':'Small preregistered engineering comparison of frozen dual dialogue core. Distinct from the standalone native generator and typed operator head; not a general-language benchmark.'}
save('report.json',report);progress('completed',candidate_for_deployment=better,results={k:{a:b for a,b in v.items() if a!='outputs'} for k,v in results.items()},deployed=False)
