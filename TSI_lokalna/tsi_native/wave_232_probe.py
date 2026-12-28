"""Seven H512-input pulses, grouped 2 / 3 / 2, on a disposable model."""
from pathlib import Path
import ast,hashlib,json,re,sys,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;OUT=W/'wave-232-v1';OUT.mkdir(exist_ok=True)
if (OUT/'report.json').exists():raise RuntimeError('Preserve completed experiment')
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
torch.set_num_threads(1)
checkpoint=W/'source-balance-v1/model.pt';cp=torch.load(checkpoint,weights_only=True);model=restore_full_text(cp);tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_full_text.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('encode','generate')],type_ignores=[]),'functions','exec'))
reference=json.loads((W/'source-balance-v1/report.json').read_text(encoding='utf-8'))
rows=reference['candidate_outputs'];baseline=[{**r} for r in rows];trace=[]
def pulse_hook(module,args,x):
    # This layer receives prompt tokens only. Token length is known input,
    # independent of any future generated answer. Seven pulses, not wall-clock sleeps.
    length=x.shape[-2];t=torch.arange(length,device=x.device,dtype=x.dtype)
    centers=torch.tensor([1,2,4,5,6,8,9],device=x.device,dtype=x.dtype)*(length-1)/10
    width=max(.35,(length-1)/35)
    envelope=torch.exp(-.5*((t[:,None]-centers[None])/width).square()).sum(-1)
    features=torch.arange(x.shape[-1],device=x.device,dtype=x.dtype)/x.shape[-1]
    direction=torch.sin(2*torch.pi*features)
    delta=.2*x.detach().square().mean(-1,keepdim=True).sqrt()*envelope[None,:,None]*direction[None,None,:]
    if len(trace)<len(rows):trace.append({'prompt_tokens':length,'pulse_centers':centers.tolist(),'groups':[2,3,2],'amplitude':.2,'relative_delta_rms':float(delta.square().mean().sqrt()/x.square().mean().sqrt().clamp_min(1e-9))})
    return x+delta
def fingerprint():
    digest=hashlib.sha256()
    for name,value in model.state_dict().items():digest.update(name.encode());digest.update(value.detach().cpu().numpy().tobytes())
    return digest.hexdigest()
before=fingerprint();handle=model.to_h512_norm.register_forward_hook(pulse_hook);outputs=[]
try:
    for row in rows:
        model._prompt_memory_cache.clear();item=generate([(row,encode(row))])[0];outputs.append(item)
        print(json.dumps({'completed':len(outputs),'kind':item['kind'],'exact':item['exact'],'selection':item['correct_selection'],'generated':item['generated']},ensure_ascii=False),flush=True)
        (OUT/'partial.json').write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
finally:handle.remove();model._prompt_memory_cache.clear()
restored=generate([(rows[0],encode(rows[0]))])[0];after=fingerprint()
def summary(items):return {'full_correct':sum(r['exact'] for r in items),'source_correct':sum(r['correct_selection'] for r in items),'n':len(items)}
report={'scope':'Experimental trained generator; seven Gaussian-envelope pulses across H512 input prompt-token positions in groups 2/3/2, gaps between groups. No training, no live-app changes, no wall-clock learning.','checkpoint_sha256':hashlib.sha256(checkpoint.read_bytes()).hexdigest(),'baseline':summary(baseline),'wave_232':summary(outputs),'baseline_outputs':baseline,'wave_outputs':outputs,'pulse_trace':trace,'weights_unchanged':before==after,'reset_restores_first_answer':restored['generated']==baseline[0]['generated'],'deployed':False}
assert report['weights_unchanged'] and report['reset_restores_first_answer']
(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:report[k] for k in ['baseline','wave_232','weights_unchanged','reset_restores_first_answer']}),flush=True)
