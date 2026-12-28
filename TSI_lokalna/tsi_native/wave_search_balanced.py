"""Fixed wave search on development data, then frozen-config validation."""
from pathlib import Path
import ast,contextlib,hashlib,json,math,re,sys,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;OUT=W/'wave-search-v2';OUT.mkdir(exist_ok=True)
if (OUT/'screen.json').exists():raise RuntimeError('Preserve completed search')
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
torch.set_num_threads(1)
cp=torch.load(W/'full-text-v1/model.pt',weights_only=True);model=restore_full_text(cp);tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_joint.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('encode','batch')],type_ignores=[]),'packer','exec'))
data=json.loads((W/'curriculum.json').read_text(encoding='utf-8'));screen=[]
for kind in ['dialogue_grounded','source_definition','missing_source','free_dialogue']:screen += [r for r in data['dev'] if r.get('kind')==kind][:3]
# Counterbalance source identifiers: the original dev definitions all use S1.
def swapped(value):return value.replace('[S1]','[SWAP]').replace('[S2]','[S1]').replace('[SWAP]','[S2]')
for row in list(screen):
    if row['kind']=='source_definition':
        extra={**row,'prompt':swapped(row['prompt']),'answer':swapped(row['answer']),'expected_source':'S2' if row['expected_source']=='S1' else 'S1','source_label_counterfactual':True}
        screen.append(extra)
validation=json.loads((W/'full-text-v1/fresh-test.json').read_text(encoding='utf-8'))
assert not {r['prompt'] for r in screen}&{r['prompt'] for r in validation}
def wave(x,amplitude,phase):
    # Fixed positional period: no dependence on future answer length.
    t=torch.arange(x.shape[-2],device=x.device)[:,None]
    f=torch.arange(x.shape[-1],device=x.device)[None]/x.shape[-1]
    return x+amplitude*x.detach().square().mean(-1,keepdim=True).sqrt()*torch.sin(2*torch.pi*(f-t/32)+phase)
@contextlib.contextmanager
def intervention(config):
    hooks=[];model._prompt_memory_cache.clear()
    if config is not None:
        a=config['amplitude'];p=config['phase'];location=config['location']
        if location=='decoder':
            for i,block in enumerate(model.base.blocks):
                hooks.append(block.register_forward_hook(lambda m,args,out,i=i:wave(out,a,p+i*math.pi/2)))
        elif location=='memory_input':
            hooks.append(model.to_h512_norm.register_forward_hook(lambda m,args,out:wave(out,a,p)))
        elif location=='memory_output':
            def hook(m,args,out):
                sequence=out[0];values=wave(sequence.data.unsqueeze(0),a,p).squeeze(0)
                return torch.nn.utils.rnn.PackedSequence(values,sequence.batch_sizes,sequence.sorted_indices,sequence.unsorted_indices),out[1]
            hooks.append(model.retained.language.expansion_context.register_forward_hook(hook))
        elif location=='memory_readout':
            hooks.append(model.cross_attention.register_forward_hook(lambda m,args,out:(wave(out[0],a,p),out[1])))
    try:yield
    finally:
        for hook in hooks:hook.remove()
        model._prompt_memory_cache.clear()
@torch.inference_mode()
def losses(rows):
    values=[];correct=0;by_kind={}
    for row in rows:
        x,y,p,g,label=batch([(row,encode(row))]);lp,selection=model(x,p,g)
        if not torch.isfinite(lp).all():raise RuntimeError('Nonfinite distribution')
        value=float(F.nll_loss(lp.flatten(0,1),y.flatten(),ignore_index=-100));hit=int(selection.argmax(-1)==label[0]);values.append(value);correct+=hit
        group=by_kind.setdefault(row['kind'],{'nll_sum':0.,'source_correct':0,'n':0});group['nll_sum']+=value;group['source_correct']+=hit;group['n']+=1
    return {'nll':sum(values)/len(values),'source_correct':correct,'n':len(rows),'by_kind':by_kind}
@torch.inference_mode()
def outputs(rows):
    results=[]
    for i,row in enumerate(rows):
        p=encode(row);ids=p[0][:p[2]];generated=[];selected=None;limit=min(110,cp['config']['context']-len(ids));ended=False
        for _ in range(limit):
            x=torch.tensor([ids]);g=torch.tensor([p[3][:p[2]]+[0]*(len(ids)-p[2])]);lp,sel=model(x,torch.tensor([p[2]]),g)
            if selected is None:selected=int(sel.argmax(-1))
            index=int(lp[0,-1].argmax())
            if index==eos:ended=True;break
            ids.append(index);generated.append(index)
        text=tok.decode(generated);results.append({**row,'generated':text,'exact':text.strip()==row['answer'].strip(),'selected_source':selected,'correct_selection':selected==p[4],'limit_reached':not ended})
        if len(rows)>20 and (i+1)%10==0:print(json.dumps({'generated':i+1,'n':len(rows)}),flush=True)
    return results
@torch.inference_mode()
def causality_check(config):
    row=screen[0];p=encode(row);x=torch.tensor([p[0][:p[2]]]);g=torch.tensor([p[3][:p[2]]]);prefix=torch.tensor([p[2]])
    with intervention(config):a,_=model(x,prefix,g)
    longer=torch.cat((x,torch.tensor([[123,124,125]])),1);groups=torch.cat((g,torch.zeros(1,3,dtype=torch.long)),1)
    with intervention(config):b,_=model(longer,prefix,groups)
    return {'max_logprob_difference':float((a[0,-1]-b[0,p[2]-1]).abs().max()),'passed':bool(torch.allclose(a[0,-1],b[0,p[2]-1],atol=2e-5,rtol=1e-5))}
with intervention(None):baseline=losses(screen)
print(json.dumps({'phase':'baseline','screen':baseline}),flush=True)
trials=[]
for location in ['decoder','memory_input','memory_output','memory_readout']:
    for amplitude in [-.5,-.2,-.05,.05,.2,.5]:
        for phase in [0.,math.pi/2]:
            config={'location':location,'amplitude':amplitude,'phase':phase,'position_period':32}
            with intervention(config):result=losses(screen)
            result['config']=config;trials.append(result)
    best=min(trials,key=lambda r:r['nll'])
    print(json.dumps({'phase':'screen','completed':len(trials),'best':best}),flush=True)
eligible=[r for r in trials if all(r['by_kind'][k]['source_correct']>=v['source_correct'] for k,v in baseline['by_kind'].items())]
best=min(eligible,key=lambda r:r['nll']) if eligible else None
selected=best['config'] if best and best['nll']<baseline['nll']*.99 else None
screen_report={'development_only':True,'baseline':baseline,'trials':trials,'selected':selected,'selection_rule':'at least 1 percent lower NLL, without fewer correct source choices in any task kind; definition labels counterbalanced','validation_used_for_selection':False}
(OUT/'screen.json').write_text(json.dumps(screen_report,indent=2),encoding='utf-8')
print(json.dumps({'phase':'selected','config':selected,'best':best}),flush=True)
if selected is None:
    (OUT/'report.json').write_text(json.dumps({'screen':screen_report,'deployed':False,'conclusion':'No eligible wave met the predeclared screening threshold.'},indent=2),encoding='utf-8');raise SystemExit()
causality=causality_check(selected);assert causality['passed']
with intervention(None):base_dev=outputs(screen);base_validation_loss=losses(validation)
with intervention(selected):wave_dev=outputs(screen);wave_validation_loss=losses(validation)
# Baseline was previously generated on exactly this validation set, model and 110-token budget.
stored=json.loads((W/'full-text-v1/fresh-report.json').read_text(encoding='utf-8'))
assert stored['checkpoint_sha256']==hashlib.sha256((W/'full-text-v1/model.pt').read_bytes()).hexdigest()
assert [r['prompt'] for r in stored['outputs']]==[r['prompt'] for r in validation]
with intervention(selected):wave_validation=outputs(validation)
def summary(rows):
    result={}
    for row in rows:
        s=result.setdefault(row['kind'],{'exact':0,'source_correct':0,'n':0});s['exact']+=row['exact'];s['source_correct']+=row['correct_selection'];s['n']+=1
    return result
with intervention(None):restored=losses(screen)
report={'screen':screen_report,'causality':causality,'dev_baseline':base_dev,'dev_wave':wave_dev,'validation_baseline':{'loss':base_validation_loss,'summary':summary(stored['outputs'])},'validation_wave':{'loss':wave_validation_loss,'summary':summary(wave_validation),'outputs':wave_validation},'after_reset_matches_baseline_loss':restored==baseline,'deployed':False,'scope':'One frozen configuration, separate 40-row comparative validation. Previously used validation set; not a new pristine external test.'}
(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k in ('causality','validation_baseline','after_reset_matches_baseline_loss')}),flush=True)
print(json.dumps({'validation_wave_loss':wave_validation_loss,'validation_wave_summary':summary(wave_validation)}),flush=True)
