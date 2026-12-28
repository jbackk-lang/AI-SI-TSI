"""Token-period response sweep: activation gain and answer quality are separate."""
from pathlib import Path
import ast,hashlib,json,math,re,sys,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;OUT=W/'wave-response-v1';OUT.mkdir(exist_ok=True)
if (OUT/'report.json').exists():raise RuntimeError('Preserve experiment')
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
torch.set_num_threads(1)
checkpoint=W/'source-balance-v1/model.pt';cp=torch.load(checkpoint,weights_only=True);model=restore_full_text(cp);tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_full_text.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('encode','batch','generate')],type_ignores=[]),'functions','exec'))
screen=json.loads((W/'wave-debias-v1/dataset.json').read_text(encoding='utf-8'))['dev']
probe=json.loads((W/'source-balance-v1/report.json').read_text(encoding='utf-8'))['candidate_outputs']
configs=[{'period_tokens':period,'phase':phase,'relative_rms':.15} for period in [2,4,8,16,32,64] for phase in [0.,math.pi/2]]
(OUT/'protocol.json').write_text(json.dumps({'configs':configs,'checkpoint_sha256':hashlib.sha256(checkpoint.read_bytes()).hexdigest(),'screen':screen,'scope':'Frequency is a period across prompt-token positions, not hardware Hz or a biological oscillation. A response peak is not proof of physical resonance or semantic improvement. Fixed energy; one fixed checkpoint.'},ensure_ascii=False,indent=2),encoding='utf-8')
config=None;capture={};prefix_length=0
def input_hook(module,args,x):
    capture['input']=x.detach().clone()
    if config is None:capture['delta_rms']=0.;return x
    t=torch.arange(x.shape[1],device=x.device,dtype=x.dtype)[:,None]
    f=torch.arange(x.shape[-1],device=x.device,dtype=x.dtype)[None]/x.shape[-1]
    raw=torch.sin(2*torch.pi*(t/config['period_tokens']+f)+config['phase'])
    delta=raw/raw.square().mean().sqrt().clamp_min(1e-9)*config['relative_rms']*x.detach().square().mean().sqrt()
    capture['delta_rms']=float(delta.square().mean().sqrt())
    return x+delta
def record(name):
    def hook(module,args,out):
        tensor=out[0] if isinstance(out,tuple) else out
        capture[name]=tensor[:,:prefix_length].detach().clone()
    return hook
hooks=[model.to_h512_norm.register_forward_hook(input_hook),model.memory_norm.register_forward_hook(record('memory')),model.cross_attention.register_forward_hook(record('readout')),model.output_norm.register_forward_hook(record('fused'))]
@torch.inference_mode()
def forward_row(row):
    global prefix_length
    x,y,p,g,label=batch([(row,encode(row))]);prefix_length=int(p[0]);model._prompt_memory_cache.clear();capture.clear()
    lp,sel=model(x,p,g)
    return {'nll':float(F.nll_loss(lp.flatten(0,1),y.flatten(),ignore_index=-100)),'source_correct':int(sel.argmax(-1)==label[0])},dict(capture)
base=[]
for row in screen:base.append(forward_row(row))
baseline={'nll':sum(m['nll'] for m,c in base)/len(base),'source_correct':sum(m['source_correct'] for m,c in base),'n':len(base)}
trials=[]
for value in configs:
    config=value;rows=[]
    for row,(baseline_row,baseline_capture) in zip(screen,base):
        metrics,current=forward_row(row);delta=current['delta_rms']
        metrics['gain']={key:float((current[key]-baseline_capture[key]).square().mean().sqrt())/max(delta,1e-9) for key in ['memory','readout','fused']}
        rows.append(metrics)
    result={'config':value,'nll':sum(r['nll'] for r in rows)/len(rows),'source_correct':sum(r['source_correct'] for r in rows),'n':len(rows),'mean_gain':{key:sum(r['gain'][key] for r in rows)/len(rows) for key in ['memory','readout','fused']}}
    trials.append(result);print(json.dumps(result),flush=True)
best_loss=min(trials,key=lambda r:r['nll']);strongest=max(trials,key=lambda r:r['mean_gain']['readout'])
(OUT/'screen.json').write_text(json.dumps({'baseline':baseline,'trials':trials,'lowest_loss':best_loss,'strongest_readout_response':strongest},indent=2),encoding='utf-8')
# Record hooks are no longer needed for autoregressive generation.
for h in hooks[1:]:h.remove()
generations=[]
for selected in [best_loss,strongest]:
    if any(r['config']==selected['config'] for r in generations):continue
    config=selected['config'];outputs=[]
    for row in probe:
        model._prompt_memory_cache.clear();item=generate([(row,encode(row))])[0];outputs.append(item)
        print(json.dumps({'stage':'generation','config':config,'completed':len(outputs),'exact':item['exact']}),flush=True)
    generations.append({'config':config,'exact':sum(r['exact'] for r in outputs),'source_correct':sum(r['correct_selection'] for r in outputs),'n':len(outputs),'outputs':outputs})
    (OUT/'generation-partial.json').write_text(json.dumps(generations,ensure_ascii=False,indent=2),encoding='utf-8')
config=None;model._prompt_memory_cache.clear();restored=generate([(probe[0],encode(probe[0]))])[0];hooks[0].remove()
report={'baseline':baseline,'trials':trials,'lowest_loss':best_loss,'strongest_readout_response':strongest,'generations':generations,'generation_baseline':{'exact':sum(r['exact'] for r in probe),'source_correct':sum(r['correct_selection'] for r in probe),'n':len(probe)},'reset_restores_first_answer':restored['generated']==probe[0]['generated'],'deployed':False,'scope':'Exploratory fixed-energy token-period sweep. Strong activation response and correct answers are separate measurements; no resonance established merely by a maximum.'}
assert report['reset_restores_first_answer']
(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:report[k] for k in ['lowest_loss','strongest_readout_response','generation_baseline']}),flush=True)
