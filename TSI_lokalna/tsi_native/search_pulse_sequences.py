"""Energy-matched comparison of grouped pulses, including 23233."""
from pathlib import Path
import ast,contextlib,hashlib,json,re,sys,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;OUT=W/'pulse-sequence-search-v1';OUT.mkdir(exist_ok=True)
if (OUT/'screen.json').exists():raise RuntimeError('Preserve completed search')
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
torch.set_num_threads(1)
checkpoint=W/'source-balance-v1/model.pt';cp=torch.load(checkpoint,weights_only=True);model=restore_full_text(cp);tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_full_text.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('encode','batch','generate')],type_ignores=[]),'functions','exec'))
data=json.loads((W/'wave-debias-v1/dataset.json').read_text(encoding='utf-8'));screen=data['dev']
reference=json.loads((W/'source-balance-v1/report.json').read_text(encoding='utf-8'))
probe=reference['candidate_outputs'];current_lengths=None;config=None;trace=[]
patterns=[[2,3,2],[2,3,2,3,3],[3,2,3],[2,2,3],[3,3,2],[2,2,2],[3,3,3],[1,2,3,2,1]]
configs=[{'groups':pattern,'signed_relative_rms':sign*.15} for pattern in patterns for sign in [1,-1]]
(OUT/'protocol.json').write_text(json.dumps({'configs':configs,'screen':screen,'checkpoint_sha256':hashlib.sha256(checkpoint.read_bytes()).hexdigest(),'selection':'lowest NLL among configurations with no fewer correct source choices in each task kind; top two receive full generation comparison; exploratory development search, not independent validation','equal_energy':'per example RMS of added activation divided by valid input RMS fixed at abs(signed_relative_rms)'},ensure_ascii=False,indent=2),encoding='utf-8')
def pulse(module,args,x):
    if config is None:return x
    lengths=current_lengths.to(device=x.device,dtype=x.dtype)
    positions=[];cursor=0
    for count in config['groups']:
        for _ in range(count):cursor+=1;positions.append(cursor)
        cursor+=1
    units=positions[-1]+1
    centers=(lengths-1)[:,None,None]*torch.tensor(positions,device=x.device,dtype=x.dtype)[None,None,:]/units
    t=torch.arange(x.shape[1],device=x.device,dtype=x.dtype)[None,:,None]
    width=((lengths-1)/(units*3.5)).clamp_min(.2)[:,None,None]
    envelope=torch.exp(-.5*((t-centers)/width).square()).sum(-1)
    valid=torch.arange(x.shape[1],device=x.device)[None,:]<lengths[:,None]
    envelope=envelope*valid
    direction=torch.sin(2*torch.pi*torch.arange(x.shape[-1],device=x.device,dtype=x.dtype)/x.shape[-1])
    raw=envelope[:,:,None]*direction[None,None,:]
    denominator=(lengths*x.shape[-1]).clamp_min(1)
    rms=((x.detach().square()*valid[:,:,None]).sum((1,2))/denominator).sqrt()
    raw_rms=(raw.square().sum((1,2))/denominator).sqrt().clamp_min(1e-9)
    delta=raw*(config['signed_relative_rms']*rms/raw_rms)[:,None,None]
    if len(trace)<2:trace.append({'config':config,'relative_rms':((delta.square().sum((1,2))/denominator).sqrt()/rms.clamp_min(1e-9)).tolist()})
    return x+delta
handle=model.to_h512_norm.register_forward_hook(pulse)
@torch.inference_mode()
def assess(rows):
    global current_lengths
    values=[];by_kind={}
    for row in rows:
        x,y,p,g,label=batch([(row,encode(row))]);current_lengths=p
        lp,sel=model(x,p,g);value=float(F.nll_loss(lp.flatten(0,1),y.flatten(),ignore_index=-100))
        hit=int(sel.argmax(-1)==label[0]);values.append(value)
        entry=by_kind.setdefault(row['kind'],{'n':0,'source_correct':0});entry['n']+=1;entry['source_correct']+=hit
    return {'nll':sum(values)/len(values),'source_correct':sum(v['source_correct'] for v in by_kind.values()),'n':len(rows),'by_kind':by_kind}
def configure(value):
    global config
    config=value;model._prompt_memory_cache.clear()
configure(None);baseline=assess(screen);trials=[]
print(json.dumps({'baseline':baseline}),flush=True)
for value in configs:
    configure(value);result=assess(screen);result['config']=value;trials.append(result)
    print(json.dumps(result),flush=True)
eligible=[r for r in trials if all(r['by_kind'][k]['source_correct']>=v['source_correct'] for k,v in baseline['by_kind'].items())]
ordered=sorted(eligible,key=lambda r:r['nll'])
report={'baseline':baseline,'trials':trials,'top_two':ordered[:2],'scope':'Development search; no deployment or training; checkpoint fixed.'}
(OUT/'screen.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
generations=[]
for entry in ordered[:2]:
    configure(entry['config']);outputs=[]
    for row in probe:
        current_lengths=torch.tensor([encode(row)[2]]);item=generate([(row,encode(row))])[0];outputs.append(item)
        print(json.dumps({'stage':'generation','config':entry['config'],'completed':len(outputs),'exact':item['exact'],'source_correct':item['correct_selection']}),flush=True)
    generations.append({'config':entry['config'],'outputs':outputs,'exact':sum(r['exact'] for r in outputs),'source_correct':sum(r['correct_selection'] for r in outputs),'n':len(outputs)})
    (OUT/'generation-partial.json').write_text(json.dumps(generations,ensure_ascii=False,indent=2),encoding='utf-8')
configure(None);current_lengths=torch.tensor([encode(probe[0])[2]]);restored=generate([(probe[0],encode(probe[0]))])[0]
handle.remove();report.update({'generations':generations,'generation_baseline':{'exact':sum(r['exact'] for r in probe),'source_correct':sum(r['correct_selection'] for r in probe),'n':len(probe)},'reset_restores_first_answer':restored['generated']==probe[0]['generated'],'energy_checks':trace,'deployed':False})
assert report['reset_restores_first_answer']
(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'baseline':report['generation_baseline'],'generations':[{k:r[k] for k in ['config','exact','source_correct','n']} for r in generations]}),flush=True)
