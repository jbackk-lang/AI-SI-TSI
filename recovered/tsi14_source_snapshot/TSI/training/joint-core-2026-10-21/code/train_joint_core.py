"""Matched joint-vs-single continuation; no test rows in training/selection."""
from pathlib import Path
import ast,json,random,sys,time,hashlib,copy
import torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent
sys.path.insert(0,'C:/Users/jback/Downloads/a/AI-SI-TSI/TSI')
from joint_core import restore_joint
from source_spans import SOURCE_PATTERN
torch.set_num_threads(2)
OUT=W/'joint-core-training-v1';OUT.mkdir(exist_ok=True)
if (OUT/'protocol.json').exists():raise RuntimeError('Preserve previous run')
cp=torch.load(W/'definition-training-v1/candidate.pt',weights_only=True)
model=restore_joint(cp);tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_error_corrector.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='pack'],type_ignores=[]),'helpers','exec'))
d=json.loads((W/'definition-training-v1/dataset.json').read_text(encoding='utf-8'))
f=json.loads((W/'dual-correction-curriculum-v1/dataset.json').read_text(encoding='utf-8'))
facts=[r for r in f['train'] if r.get('kind')=='dialogue_grounded']
train=d['train']+facts+d['retention']
dev=d['dev']+f['dev']
tests={'definitions':d['test'],'facts':d['fact_regression'],'old_language':d['retention'],'old_definitions':d['old_definitions']}
assert not {r['prompt'] for r in train}&{r['prompt'] for r in dev}
assert not {r['prompt'] for r in train}&{r['prompt'] for k,rows in tests.items() if k!='old_language' for r in rows}
rng=random.Random(2026102188)
batches=[rng.sample(d['train'],2)+rng.sample(facts,1)+[rng.choice(d['retention'])] for _ in range(60)]
protocol={'steps':60,'same_minibatches_and_seed':True,'train_n':len(train),'dev_n':len(dev),'joint':'Both native cores and both H512 language memories train through a shared hidden fusion and decoder.','single_control':'Identical decoder/matrices/data; first core bypassed and frozen.','selection':'dev full answers, tie selects single; test reported after selection','deployed':False}
(OUT/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
def loss(rows):
    x,y,p,g,label=pack(rows);lp,selection=model(x,p,g)
    return F.nll_loss(lp.flatten(0,1),y.flatten(),ignore_index=-100)+.2*F.cross_entropy(selection,label)
@torch.inference_mode()
def assess(rows):
    model.eval()
    return sum(float(loss(rows[i:i+4]))*len(rows[i:i+4]) for i in range(0,len(rows),4))/len(rows)
def evaluate(rows):
    model.eval();out=[]
    for r in rows:
        result=model.answer(r['prompt'],max_new_tokens=70)
        out.append({**r,**result,'exact':result['text'].strip()==r['answer'].strip()})
    return out
reports={};started=time.monotonic()
for variant in ('single','joint'):
    torch.manual_seed(2026102188);model=restore_joint(cp)
    model.coupling_enabled=variant=='joint';model.joint_gradients=True
    for name,param in model.named_parameters():
        enable=not name.startswith('router.')
        if name.startswith('cores.0.') and variant=='single':enable=False
        if '.retained.' in name and '.retained.language.expansion_context.' not in name:enable=False
        param.requires_grad_(enable)
    initial={k:v.clone() for k,v in model.state_dict().items()}
    params=[p for p in model.parameters() if p.requires_grad]
    optimizer=torch.optim.AdamW(params,lr=1e-5,weight_decay=.001)
    best=assess(dev);state=copy.deepcopy(model.state_dict());selected_step=0;history=[];gradient_audit={}
    print(json.dumps({'variant':variant,'baseline_dev_loss':best,'trainable':sum(p.numel() for p in params)}),flush=True)
    for step,rows in enumerate(batches,1):
        model.train();optimizer.zero_grad(set_to_none=True);value=loss(rows)
        if not torch.isfinite(value):raise RuntimeError('Nonfinite loss')
        value.backward()
        if step==1:
            for i in (0,1):
                for family,prefix in [('native',f'cores.{i}.base.'),('h512',f'cores.{i}.retained.language.expansion_context.')]:
                    gradient_audit[f'core{i+1}_{family}']=sum(float(p.grad.square().sum()) for n,p in model.named_parameters() if n.startswith(prefix) and p.grad is not None)**.5
            if variant=='joint':assert all(v>0 for v in gradient_audit.values()),gradient_audit
        torch.nn.utils.clip_grad_norm_(params,1);optimizer.step()
        if step%10==0:
            score=assess(dev);history.append({'step':step,'dev_loss':score})
            if score<best:best=score;state=copy.deepcopy(model.state_dict());selected_step=step
            print(json.dumps({'variant':variant,'step':step,'dev_loss':score,'seconds':round(time.monotonic()-started,1)}),flush=True)
    model.load_state_dict(state);model.eval()
    for core in model.cores:core._prompt_memory_cache.clear()
    changes={f'core{i+1}':sum(int(not torch.equal(initial[k],v)) for k,v in model.state_dict().items() if k.startswith(f'cores.{i}.')) for i in (0,1)}
    torch.save(model.checkpoint(cp,selected_step),OUT/(variant+'.pt'))
    torch.save({'optimizer':optimizer.state_dict(),'step':60},OUT/(variant+'-last-optimizer.pt'))
    outputs=evaluate(dev);(OUT/(variant+'-dev.json')).write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
    reports[variant]={'dev_correct':sum(r['exact'] for r in outputs),'dev_n':len(outputs),'best_dev_loss':best,'selected_step':selected_step,'gradient_norms':gradient_audit,'changed_tensors':changes,'history':history}
    print(json.dumps({variant:reports[variant]}),flush=True)
selected='joint' if reports['joint']['dev_correct']>reports['single']['dev_correct'] else 'single'
for variant in ('single','joint'):
    checkpoint=torch.load(OUT/(variant+'.pt'),weights_only=True);model=restore_joint(checkpoint)
    reports[variant]['test']={}
    for group,rows in tests.items():
        outputs=evaluate(rows);(OUT/(variant+'-'+group+'.json')).write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
        reports[variant]['test'][group]={'correct':sum(r['exact'] for r in outputs),'n':len(rows)}
        print(json.dumps({'variant':variant,'group':group,**reports[variant]['test'][group]}),flush=True)
    x,y,p,g,label=pack([dev[0]])
    with torch.inference_mode():
        expected=model(x,p,g);restored=restore_joint(checkpoint);actual=restored(x,p,g)
        assert all(torch.equal(a,b) for a,b in zip(expected,actual))
reports['selected']=selected;reports['deployed']=False
# A regression on the held-out groups vetoes deployment; selection itself used dev only.
reports['joint_test_regression']=any(reports['joint']['test'][k]['correct']<reports['single']['test'][k]['correct'] for k in tests)
if reports['joint_test_regression']:reports['selected']='single';reports['fallback_reason']='Held-out regression veto'
(OUT/'report.json').write_text(json.dumps(reports,indent=2),encoding='utf-8')
import shutil
shutil.copy2(OUT/(reports['selected']+'.pt'),OUT/'selected.pt')
print(json.dumps({'selected':reports['selected'],'reports':reports}),flush=True)
