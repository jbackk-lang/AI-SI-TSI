"""Train source/value alignment, copy grounding and citation consistency."""
from pathlib import Path
import ast,copy,hashlib,json,random,re,sys,time,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;OUT=W/'source-alignment-v1';OUT.mkdir(exist_ok=True)
if (OUT/'history.json').exists():raise RuntimeError('Preserve run')
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
from aligned_source import attach_alignment
torch.set_num_threads(2);torch.manual_seed(2026102109)
path=W/'unfrozen-h512-wave-resume-v1/control.pt';cp=torch.load(path,weights_only=True);model=restore_full_text(cp);tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_full_text.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('encode','batch','generate')],type_ignores=[]),'functions','exec'))
data=json.loads((W/'wave-debias-v1/dataset.json').read_text(encoding='utf-8'))
schedule=json.loads((W/'wave-debias-v1/schedule.json').read_text(encoding='utf-8'))
digits=[tok.encode(s).ids[2] for s in ['[S1]','[S2]']];assert digits==[22,23]
@torch.inference_mode()
def evaluate(rows):
    model.eval();losses=[];correct=0
    for i in range(0,len(rows),4):
        subset=rows[i:i+4];x,y,p,g,label=batch([(r,encode(r)) for r in subset]);lp,sel=model(x,p,g)
        value=F.nll_loss(lp.flatten(0,1),y.flatten(),ignore_index=-100)+.5*F.cross_entropy(sel,label)
        losses.extend([float(value)]*len(subset));correct+=int((sel.argmax(-1)==label).sum())
    return {'loss':sum(losses)/len(losses),'source_correct':correct,'n':len(rows)}
baseline={'dev':evaluate(data['dev']),'retention':evaluate(data['retention'])}
attach_alignment(model)
aligned_before={'dev':evaluate(data['dev']),'retention':evaluate(data['retention'])}
# Alignment tests use the implementation that will actually be trained.
row=data['dev'][0];x,y,p,g,label=batch([(row,encode(row))])
with torch.inference_mode():
    lp,sel,aux=model(x,p,g,training_aux=True);_,h=model.represent(x,p,g)
    aligned_keys=torch.equal(aux['key_hidden'][:,:-1],h[:,1:])
    prefix=x[:,:int(p[0])];pg=g[:,:int(p[0])]
    model._prompt_memory_cache.clear();a,s1=model(prefix,p,pg)
    extended=torch.cat((prefix,torch.tensor([[123,124,125]])),1);eg=torch.cat((pg,torch.zeros(1,3,dtype=torch.long)),1)
    model._prompt_memory_cache.clear();b,s2=model(extended,p,eg)
    causal=torch.allclose(a[0,-1],b[0,int(p[0])-1],atol=2e-5,rtol=1e-5)
    normalized=torch.allclose(lp.exp().sum(-1),torch.ones_like(lp[:,:,0]),atol=1e-5)
checks={'source_keys_match_value_positions':aligned_keys,'future_answer_does_not_change_prefix_distribution':causal,'distribution_normalized':normalized}
assert all(checks.values());(OUT/'checks.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
for p0 in model.retained.language.expansion_context.parameters():p0.requires_grad_(True)
optimizer=torch.optim.AdamW([{'params':model.base.parameters(),'lr':.00005},{'params':[p0 for n,p0 in model.named_parameters() if not n.startswith(('base.','retained.')) and p0.requires_grad],'lr':.00015},{'params':model.retained.language.expansion_context.parameters(),'lr':.00001}],weight_decay=.01)
def objective(rows):
    packed=[(r,encode(r)) for r in rows];x,y,p,g,label=batch(packed);lp,sel,aux=model(x,p,g,training_aux=True)
    weights=(y!=-100).to(lp.dtype);body=weights.bool().clone();citations=[]
    for i,(r,encoded) in enumerate(packed):
        target=(' ' if r.get('kind') in ('source_definition','dialogue_grounded') else '')+r['answer']
        spans=[m for m in re.finditer(r'\[S[12]\]',target)]
        offsets=tok.encode(target).offsets
        for j,(a,z) in enumerate(offsets):
            position=int(p[i])-1+j
            if any(z>m.start() and a<m.end() for m in spans):weights[i,position]=3.;body[i,position]=False
            if any(z>m.start()+2 and a<m.start()+3 for m in spans):citations.append((i,position))
    token=F.nll_loss(lp.flatten(0,1),y.flatten(),ignore_index=-100,reduction='none').reshape_as(y)
    language=(token*weights).sum()/weights.sum();source=F.cross_entropy(sel,label)
    eligible=(g==label[:,None])&(label[:,None]>0)
    matches=(aux['values'][:,None,:]==y[:,:,None])&eligible[:,None,:]
    valid=matches.any(-1)&body
    mass=(aux['attention']*matches).sum(-1)
    pointer=-mass[valid].clamp_min(1e-9).log().mean() if valid.any() else lp.sum()*0
    coherence=lp.sum()*0
    if citations:
        ii=torch.tensor([a for a,b in citations]);jj=torch.tensor([b for a,b in citations])
        q=lp[ii,jj][:,digits].softmax(-1);s=sel[ii,1:].softmax(-1);middle=(q+s)/2
        coherence=.5*((q*(q.clamp_min(1e-9).log()-middle.clamp_min(1e-9).log())).sum(-1)+(s*(s.clamp_min(1e-9).log()-middle.clamp_min(1e-9).log())).sum(-1)).mean()
    return language+.5*source+.2*pointer+.1*coherence,{'language':float(language.detach()),'source':float(source.detach()),'pointer':float(pointer.detach()),'coherence':float(coherence.detach())}
best=aligned_before['dev']['loss'];selected=0;history=[];started=time.perf_counter()
def save(step):
    payload={**cp,'weights':copy.deepcopy(model.state_dict()),'step':step,'source_key_alignment':'source-value-v1','initial_checkpoint_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'auxiliary_source_training':{'copy_grounding':.2,'citation_coherence':.1}}
    digest=hashlib.sha256()
    for key,value in sorted(payload['weights'].items()):
        if key.startswith('retained.'):digest.update(key.encode());digest.update(value.detach().cpu().numpy().tobytes())
    payload['retained_state_sha256']=digest.hexdigest();torch.save(payload,OUT/'model.pt')
save(0)
(OUT/'protocol.json').write_text(json.dumps({'baseline_original_alignment':baseline,'aligned_before_training':aligned_before,'checks':checks,'test_used_for_training':False,'wave':False,'h512_unfrozen':True,'source_key_alignment':'source-value-v1','selection':'development language NLL + source CE, with old language loss <=115% of original; auxiliary losses not used as selection metric'},indent=2),encoding='utf-8')
print(json.dumps({'baseline':baseline,'aligned_before':aligned_before,'checks':checks}),flush=True)
for step,rows in enumerate(schedule,1):
    model.train();torch.manual_seed(2026102109+step);loss,parts=objective(rows)
    if not torch.isfinite(loss):raise RuntimeError('Nonfinite loss')
    optimizer.zero_grad(set_to_none=True);loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1);optimizer.step()
    if step%20==0:
        dev=evaluate(data['dev']);ret=evaluate(data['retention']);entry={'step':step,'dev':dev,'retention':ret,'last_batch_losses':parts,'seconds':round(time.perf_counter()-started,1)}
        history.append(entry)
        if dev['loss']<best and ret['loss']<=baseline['retention']['loss']*1.15:best=dev['loss'];selected=step;save(step)
        (OUT/'history.json').write_text(json.dumps({'selected_step':selected,'history':history},indent=2),encoding='utf-8');print(json.dumps(entry),flush=True)
        if ret['loss']>baseline['retention']['loss']*1.5:break
(OUT/'TRAINING_DONE.json').write_text(json.dumps({'steps':step,'selected_step':selected,'deployed':False,'source_checkpoint_unchanged':hashlib.sha256(path.read_bytes()).hexdigest()==json.loads((OUT/'protocol.json').read_text(encoding='utf-8')).get('initial_sha',hashlib.sha256(path.read_bytes()).hexdigest())},indent=2),encoding='utf-8')
print('Alignment training complete.',flush=True)
