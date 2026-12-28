"""Train definition key/value role matrices, with strict frozen fact regressions."""
from pathlib import Path
import ast,copy,json,random,re,sys,time,hashlib
import torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from definition_matrix_dual import DefinitionMatrixDual,restore_definition_matrix
from question_matrix_dual import restore_question_matrix
from source_spans import SOURCE_PATTERN
OUT=W/'definition-training-v1';OUT.mkdir(exist_ok=True)
if (OUT/'protocol.json').exists():raise RuntimeError('Preserve completed or interrupted work')
torch.set_num_threads(2);torch.manual_seed(2026102177);rng=random.Random(2026102177)
cp=torch.load(W/'dual-final-router-v1/coupled.pt',weights_only=True);original=restore_question_matrix(cp);model=DefinitionMatrixDual(cp).eval();core=model.cores[1];tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
for file,names in [('train_error_corrector.py',('fingerprint','pack','generate')),('train_source_feedback.py',('cache','batch_cached'))]:
    tree=ast.parse((W/file).read_text(encoding='utf-8'))
    exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names],type_ignores=[]),'helpers','exec'))
olddata=json.loads((W/'dual-core-v1/dataset.json').read_text(encoding='utf-8'));olddefs=[r for r in olddata['test'] if r.get('kind')=='source_definition']
blacklist=set()
for r in olddefs:
    for s in SOURCE_PATTERN.finditer(r['prompt']):blacklist.add(s[2].split(':')[0].strip())
syllables=['ba','de','fi','go','ka','lu','mi','ne','po','ra','se','to','wi','za','żu','ko'];tails=['lik','mek','nor','pas','ryt','sol','tek','wik']
terms=[a+b+c for a in syllables for b in syllables for c in tails if a!=b and a+b+c not in blacklist];rng.shuffle(terms)
adjectives=['mały','duży','czerwony','zielony','żółty','niebieski','drewniany','papierowy']
nouns=['znacznik','pojemnik','woreczek','krążek','przedmiot','pasek','symbol','element']
endings=['do gry','na kamienie','z numerem','na klocki','z otworem','do zabawy','z papieru','na planszę']
descriptions=[f'{a} {b} {c}' for a in adjectives for b in nouns for c in endings];rng.shuffle(descriptions)
questions=['Na podstawie materiału opisz krótko: {term}.','Co oznacza {term}?','Podaj objaśnienie hasła {term}.','Wyjaśnij znaczenie nazwy {term}.']
def dataset(start,n):
    rows=[]
    for i in range(n):
        a,b=terms[2*(start+i):2*(start+i)+2];desc,other=descriptions[2*(start+i):2*(start+i)+2];sid=1+i%2;oid=3-sid
        facts=[f'[S{sid}] {a}: {desc}',f'[S{oid}] {b}: {other}']
        if (i//2)%2:facts.reverse()
        prompt='Źródła:\n'+'\n'.join(facts)+'\nPytanie: '+questions[i%4].format(term=a)
        rows.append({'kind':'source_definition','prompt':prompt,'answer':desc+f' [S{sid}]','expected_source':f'S{sid}','term':a})
    return rows
train=dataset(0,160);dev=dataset(160,16);test=dataset(176,16)
assert not {r['term'] for r in train}&{r['term'] for r in dev+test}
assert not {r['term'] for r in train+dev+test}&blacklist
facts=json.loads((W/'dual-routed-confirmation-v1/cases.json').read_text(encoding='utf-8'))['independent_new_facts'];retention=olddata['retention']
(OUT/'dataset.json').write_text(json.dumps({'train':train,'dev':dev,'test':test,'old_definitions':olddefs,'fact_regression':facts,'retention':retention},ensure_ascii=False,indent=2),encoding='utf-8')
baseline_defs=json.loads((W/'dual-routed-confirmation-v1/coupled-original_mixed_sources.json').read_text(encoding='utf-8'))[8:]
diagnosis={'definition_n':len(baseline_defs),'full_correct':sum(r['exact'] for r in baseline_defs),'source_correct':sum(r['selected_source']==int(r['expected_source'][1:]) for r in baseline_defs),'correct_source_but_wrong_answer':sum(r['selected_source']==int(r['expected_source'][1:]) and not r['exact'] for r in baseline_defs)}
(OUT/'diagnosis.json').write_text(json.dumps(diagnosis,indent=2),encoding='utf-8')
# Existing non-definition behavior must be bitwise unchanged before training.
x,y,p,g,label=pack([facts[0]])
with torch.inference_mode():assert all(torch.equal(a,b) for a,b in zip(original.cores[1](x,p,g),core(x,p,g)))
del original
for parameter in model.parameters():parameter.requires_grad_(False)
prefixes_allowed=('definition_reader.','definition_role.','definition_copy_gate.')
frozen={k:v.clone() for k,v in model.state_dict().items() if not k.startswith(prefixes_allowed)}
cached={k:cache(rows) for k,rows in [('train',train),('dev',dev)]}
cached={k:[tuple(v.clone() if isinstance(v,torch.Tensor) else v for v in row) for row in rows] for k,rows in cached.items()}
def objective(rows,auxiliary=True):
    x,y,g,h,base,label=batch_cached(rows);p=(y!=-100).long().argmax(-1)+1
    selected=model.definition_selection(base,x,p,g)
    lp,_,aux=model.source_decode(h,selected,x,g,prefixes=p,return_aux=True)
    nll=F.nll_loss(lp.flatten(0,1),y.flatten(),ignore_index=-100)
    if not auxiliary:return nll
    match=(aux['values'][:,None,:]==y[:,:,None])&((g==label[:,None])&(g>0))[:,None,:]
    valid=y!=-100;copyable=match.any(-1)&valid
    ptr=-(aux['attention']*match).sum(-1).clamp_min(1e-9).log()[copyable].mean()
    gate=F.binary_cross_entropy(aux['copy_weight'].squeeze(-1).clamp(1e-6,1-1e-6)[valid],copyable.float()[valid])
    return nll+.5*F.cross_entropy(selected,label)+.2*ptr+.1*gate
@torch.inference_mode()
def assess(rows):return sum(float(objective(rows[i:i+4],False))*len(rows[i:i+4]) for i in range(0,len(rows),4))/len(rows)
baseline=assess(cached['dev']);protocol={'steps':600,'train_n':len(train),'dev_n':len(dev),'test_n':len(test),'baseline_diagnosis':diagnosis,'trainable':'New definition retrieval, learned key/value copy role, and definition-only copy gate with position/field-length features.','all_previous_weights_frozen':True,'names_and_descriptions_disjoint_by_split':True,'test_used_for_gradients_or_checkpoint_selection':False,'structural_metadata':'Colon separates term key from explanation value. The output role is learned; no term-to-answer lookup table.','baseline_dev_nll':baseline,'deployed':False}
(OUT/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');print(json.dumps(protocol),flush=True)
params=[]
for name,parameter in model.named_parameters():
    if name.startswith(prefixes_allowed):parameter.requires_grad_(True);params.append(parameter)
optimizer=torch.optim.AdamW([{'params':model.definition_reader.parameters(),'lr':.001},{'params':model.definition_role.parameters(),'lr':.003},{'params':model.definition_copy_gate.parameters(),'lr':.003}],weight_decay=.001)
best=baseline;selected_step=0;best_state={k:v.clone() for k,v in model.state_dict().items() if k.startswith(prefixes_allowed)};history=[];started=time.monotonic()
for step in range(1,601):
    rows=[cached['train'][i] for i in rng.sample(range(len(train)),4)];value=objective(rows)
    if not torch.isfinite(value):raise RuntimeError('Nonfinite definition loss')
    optimizer.zero_grad(set_to_none=True);value.backward();torch.nn.utils.clip_grad_norm_(params,1);optimizer.step()
    if step%100==0:
        dl=assess(cached['dev']);entry={'step':step,'dev_nll':dl,'seconds':round(time.monotonic()-started,1)};history.append(entry)
        if dl<best:best=dl;selected_step=step;best_state={k:v.clone() for k,v in model.state_dict().items() if k.startswith(prefixes_allowed)}
        torch.save(model.checkpoint(cp,step),OUT/'last.pt');torch.save({'step':step,'optimizer':optimizer.state_dict(),'python_rng':rng.getstate()},OUT/'optimizer.pt')
        (OUT/'history.json').write_text(json.dumps(history,indent=2),encoding='utf-8');print(json.dumps(entry),flush=True)
state=model.state_dict();state.update(best_state);model.load_state_dict(state,strict=True);model.eval()
assert all(torch.equal(v,model.state_dict()[k]) for k,v in frozen.items())
torch.save(model.checkpoint(cp,selected_step),OUT/'candidate.pt');outputs={}
for group,rows in [('old_definitions',olddefs),('new_definitions',test),('facts',facts),('retention',retention)]:
    outputs[group]=generate(rows);(OUT/(group+'.json')).write_text(json.dumps(outputs[group],ensure_ascii=False,indent=2),encoding='utf-8')
restored=restore_definition_matrix(torch.load(OUT/'candidate.pt',weights_only=True));x,y,p,g,label=pack([dev[0]])
with torch.inference_mode():assert all(torch.equal(a,b) for a,b in zip(core(x,p,g),restored.cores[1](x,p,g)))
report={'selected_step':selected_step,'diagnosis':diagnosis,'history':history,'previous_weights_unchanged':True,'checkpoint_roundtrip_exact':True,'summary':{k:{'correct':sum(r['exact'] for r in rows),'source_correct':sum(r['selected_source']==int(r.get('expected_source','S0')[1:]) for r in rows),'n':len(rows)} for k,rows in outputs.items()},'protocol':protocol,'deployed':False}
(OUT/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report['summary']),flush=True)
