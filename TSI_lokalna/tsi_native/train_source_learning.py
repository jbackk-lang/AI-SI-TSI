"""Rehearse longer definitions, absent information and source roles together."""
from pathlib import Path
import ast,json,random,sys,time,copy,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from source_learning_joint import extend_source_learning
from source_spans import SOURCE_PATTERN
torch.set_num_threads(2);torch.manual_seed(2026102201);rng=random.Random(2026102201)
OUT=W/'source-learning-v1';OUT.mkdir(exist_ok=True)
if (OUT/'protocol.json').exists():raise RuntimeError('Preserve preceding run')
cp=torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True);model=extend_source_learning(restore_joint(cp));core=model.cores[1];tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_error_corrector.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='pack'],type_ignores=[]),'helpers','exec'))
d=json.loads((W/'definition-training-v1/dataset.json').read_text(encoding='utf-8'))
f=json.loads((W/'dual-correction-curriculum-v1/dataset.json').read_text(encoding='utf-8'))
rehearsal=json.loads((W/'joint-rehearsal-v1/dataset.json').read_text(encoding='utf-8'))
defs=[]
for i,r in enumerate([r for r in f['train'] if r.get('kind')=='source_definition']+d['train'][:80]):
    r=dict(r);r['prompt']=r.get('original_prompt',r['prompt'])
    source=next((m for m in SOURCE_PATTERN.finditer(r['prompt']) if int(m[1])==int(r['expected_source'][1:])),None)
    if source and ':' in source[2]:
        term=source[2].split(':',1)[0].strip();q=['Wskaż, co opisuje pojęcie {t}, zgodnie z tym materiałem.','Wyjaśnij nazwę {t} na podstawie źródła.','Co oznacza {t}?'][i%3].format(t=term)
        r['prompt']=r['prompt'].split('\nPytanie:')[0]+'\nPytanie: '+q
    defs.append(r)
def absent(base,questions,n):
    rows=[]
    for i in range(n):
        r=base[i%len(base)];src=r['prompt'].split('\nPytanie:')[0]
        q=questions[i%len(questions)]
        rows.append({'kind':'missing_source','prompt':src+'\nPytanie: '+q,'answer':'Podane źródło nie zawiera tej informacji.','expected_source':'S0'})
    assert len({r['prompt'] for r in rows})==len(rows)
    return rows
missing=absent(defs,['Podaj cenę mojego przejazdu.','O której mam jutro wizytę?','Jaki adres ma moja szkoła?','Kto będzie na moim spotkaniu?'],64)
missing_dev=absent(d['dev'],['Jaką kwotę zapłacę za nocleg?','Kiedy zaczyna się mój koncert?'],16)
facts=rehearsal['facts_train'][:96]
factdev=rehearsal['dev'][:12];defdev=d['dev']
train_prompts={r['prompt'] for r in defs+missing+facts}
assert not train_prompts&{r['prompt'] for r in defdev+factdev+missing_dev}
(OUT/'dataset.json').write_text(json.dumps({'definitions':defs,'missing':missing,'facts':facts,'definition_dev':defdev,'fact_dev':factdev,'missing_dev':missing_dev},ensure_ascii=False,indent=2),encoding='utf-8')
for p in model.parameters():p.requires_grad_(False)
allowed=('definition_readout.','definition_reader.','definition_role.','definition_copy_gate.','question_reader.','absence_adapter.','source_feedback.')
immutable={k:v.clone() for k,v in model.state_dict().items() if not k.startswith(allowed)}
@torch.inference_mode()
def cache(rows):
    result=[]
    for start in range(0,len(rows),4):
        batch=rows[start:start+4];x,y,p,g,label=pack(batch)
        _,h,q,src,present,old=model.reader_features(x,p,g)
        for i,r in enumerate(batch):
            length=pack([r])[0].shape[1]
            result.append((x[i,:length].clone(),y[i,:length].clone(),g[i,:length].clone(),h[i,:length].clone(),q[i].clone(),src[i].clone(),present[i].clone(),old[i].clone(),int(label[i])))
    return result
cached={}
for name,rows in [('definitions',defs),('missing',missing),('facts',facts),('definition_dev',defdev),('fact_dev',factdev),('missing_dev',missing_dev)]:
    cached[name]=[tuple(v.clone() if isinstance(v,torch.Tensor) else v for v in row) for row in cache(rows)]
    print(json.dumps({'cached':name,'n':len(rows)}),flush=True)
def objective(rows,auxiliary=True):
    n=max(len(r[0]) for r in rows);b=len(rows);x=torch.full((b,n),pad,dtype=torch.long);y=torch.full_like(x,-100);g=torch.zeros_like(x);h=torch.zeros(b,n,core.width)
    for i,r in enumerate(rows):
        length=len(r[0]);x[i,:length]=r[0];y[i,:length]=r[1];g[i,:length]=r[2];h[i,:length]=r[3]
    q,src,present,old=[torch.stack([r[j] for r in rows]) for j in (4,5,6,7)];label=torch.tensor([r[8] for r in rows]);p=(y!=-100).long().argmax(-1)+1
    base=model.question_reader(q,src,present,old);selection=model.definition_selection(base,x,p,g)
    lp,_,aux=model.source_decode(h,selection,x,g,prefixes=p,return_aux=True)
    nll=F.nll_loss(lp.flatten(0,1),y.flatten(),ignore_index=-100)
    if not auxiliary:return nll
    valid=y!=-100;matches=(aux['values'][:,None,:]==y[:,:,None])&((g==label[:,None])&(g>0))[:,None,:]
    copyable=matches.any(-1)&valid
    ptr=-(aux['attention']*matches).sum(-1).clamp_min(1e-9).log()[copyable].mean() if copyable.any() else nll*0
    gate=F.binary_cross_entropy(aux['copy_weight'].squeeze(-1).clamp(1e-6,1-1e-6)[valid],copyable.float()[valid])
    return nll+.4*F.cross_entropy(selection,label)+.15*ptr+.05*gate
@torch.inference_mode()
def assess(rows):return sum(float(objective(rows[i:i+4],False))*len(rows[i:i+4]) for i in range(0,len(rows),4))/len(rows)
baseline={k:assess(cached[k]) for k in ('definition_dev','fact_dev','missing_dev')}
protocol={'steps':600,'baseline':baseline,'rehearsal':'2 definitions + 1 missing-information task + 1 factual recall in every batch','selection':'Definition plus missing dev NLL, factual dev guard <= max(initial*1.25, initial+.01)','training_scope':allowed,'backbones_and_H512_frozen':True,'test_used_for_gradients_or_selection':False,'no_source_free_output_changes_by_adapter':True,'deployed':False}
(OUT/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');print(json.dumps(protocol),flush=True)
params=[]
for name,p in model.named_parameters():
    if name.startswith(allowed):p.requires_grad_(True);params.append(p)
slow=[p for n,p in model.named_parameters() if n.startswith(('question_reader.','source_feedback.'))]
fast=[p for n,p in model.named_parameters() if n.startswith(allowed[:4]+('absence_adapter.',))]
optimizer=torch.optim.AdamW([{'params':slow,'lr':.0001},{'params':fast,'lr':.0005}],weight_decay=.001)
best=baseline['definition_dev']+baseline['missing_dev'];state={k:v.clone() for k,v in model.state_dict().items() if k.startswith(allowed)};selected=0;history=[];started=time.monotonic()
for step in range(1,601):
    rows=rng.sample(cached['definitions'],2)+[rng.choice(cached['missing']),rng.choice(cached['facts'])]
    value=objective(rows);optimizer.zero_grad(set_to_none=True)
    if not torch.isfinite(value):raise RuntimeError('Nonfinite source learning loss')
    value.backward();torch.nn.utils.clip_grad_norm_(params,1);optimizer.step()
    if step%100==0:
        scores={k:assess(cached[k]) for k in baseline};score=scores['definition_dev']+scores['missing_dev']
        if score<best and scores['fact_dev']<=max(baseline['fact_dev']*1.25,baseline['fact_dev']+.01):
            best=score;selected=step;state={k:v.clone() for k,v in model.state_dict().items() if k.startswith(allowed)}
        entry={'step':step,**scores,'seconds':round(time.monotonic()-started,1)};history.append(entry)
        torch.save(model.checkpoint(cp,step),OUT/'last.pt');torch.save({'step':step,'optimizer':optimizer.state_dict(),'rng':rng.getstate()},OUT/'optimizer.pt')
        (OUT/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(entry),flush=True)
        if scores['fact_dev']>max(baseline['fact_dev']*3,baseline['fact_dev']+.2):print('Stopped: factual regression',flush=True);break
weights=model.state_dict();weights.update(state);model.load_state_dict(weights);model.eval();assert all(torch.equal(v,model.state_dict()[k]) for k,v in immutable.items())
torch.save(model.checkpoint(cp,selected),OUT/'candidate.pt')
PREV=W/'joint-rehearsal-protected-v1';summaries={}
for group in ('old_errors','fresh_facts','new_definitions','old_language','original_sources','original_dev','dictionary_40'):
    rows=json.loads((PREV/(group+'.json')).read_text(encoding='utf-8'));outputs=[]
    for i,r in enumerate(rows):
        a=model.answer(r['prompt'],max_new_tokens=110);outputs.append({**r,**a,'exact':a['text'].strip()==r['answer'].strip()})
        (OUT/(group+'.json')).write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
        if (i+1)%8==0:print(json.dumps({'group':group,'completed':i+1,'correct':sum(r['exact'] for r in outputs)}),flush=True)
    summaries[group]={'correct':sum(r['exact'] for r in outputs),'n':len(rows)};print(json.dumps({group:summaries[group]}),flush=True)
restored=restore_joint(torch.load(OUT/'candidate.pt',weights_only=True));x,y,p,g,label=pack([defdev[0]])
with torch.inference_mode():assert all(torch.equal(a,b) for a,b in zip(model(x,p,g),restored(x,p,g)))
report={'selected_step':selected,'history':history,'summary':summaries,'protocol':protocol,'backbones_unchanged':True,'roundtrip_exact':True,'deployed':False}
(OUT/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(summaries),flush=True)
