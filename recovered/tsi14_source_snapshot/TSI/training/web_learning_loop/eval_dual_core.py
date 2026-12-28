"""Compare single/dual full replies; the router is latched before generation."""
from pathlib import Path
import ast,hashlib,json,re,sys,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;OUT=W/'dual-core-v1'
if not (OUT/'TRAINING_DONE.json').exists():raise RuntimeError('Training not complete')
if (OUT/'report.json').exists():raise RuntimeError('Preserve results')
sys.path.insert(0,'C:/Users/jback/Downloads/a/AI-SI-TSI/TSI')
from full_text_source import restore_full_text
from dual_core import DualCoreTSI,restore_dual
torch.set_num_threads(1)
tree=ast.parse((W/'train_full_text.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='encode'],type_ignores=[]),'packing','exec'))
data=json.loads((OUT/'dataset.json').read_text(encoding='utf-8'));protocol=json.loads((OUT/'protocol.json').read_text(encoding='utf-8'))
base=json.loads((W/'unfrozen-h512-wave-resume-v1/report.json').read_text(encoding='utf-8'))['results']['control']
assert protocol['initial_checkpoint_sha256']==hashlib.sha256((W/'unfrozen-h512-wave-resume-v1/control.pt').read_bytes()).hexdigest()
@torch.inference_mode()
def generate(row):
    encoded=encode(row);prefix=encoded[2];ids=encoded[0][:prefix];tokens=[];chosen=None;selection=None;route_probs=None;diagnostics={}
    for _ in range(min(110,cp['config']['context']-len(ids))):
        x=torch.tensor([ids]);g=torch.tensor([encoded[3][:prefix]+[0]*(len(ids)-prefix)])
        if isinstance(model,DualCoreTSI):
            if chosen is None:
                lp,sel,info=model(x,torch.tensor([prefix]),g,return_branches=True)
                chosen=int(info['chosen_core'][0]);route_probs=info['route_probabilities'][0].tolist()
                diagnostics={'first_token_per_core':[int(v[0,-1].argmax()) for v in info['logp']],'source_choice_per_core':[int(v[0].argmax()) for v in info['selection']]}
            else:lp,sel=model(x,torch.tensor([prefix]),g,chosen_core=chosen)
        else:lp,sel=model(x,torch.tensor([prefix]),g)
        if selection is None:selection=int(sel[0].argmax())
        index=int(lp[0,-1].argmax())
        if index==eos:break
        ids.append(index);tokens.append(index)
    value=tok.decode(tokens)
    return {**row,'generated':value,'exact':value.strip()==row['answer'].strip(),'selected_source':selection,'correct_selection':selection==encoded[4],'chosen_core':chosen,'route_probabilities':route_probs,'route_locked_for_entire_answer':isinstance(model,DualCoreTSI),'router_sees_answer':False,**diagnostics}
def summarize(rows):
    return {'n':len(rows),'full_correct':sum(r['exact'] for r in rows),'source_correct':sum(r['correct_selection'] for r in rows),'citation_correct':sum(re.findall(r'\[S[12]\]',r['generated'])==['['+r['expected_source']+']'] for r in rows if r.get('expected_source') in ('S1','S2')),'routes':{str(i):sum(r.get('chosen_core')==i for r in rows) for i in [0,1]}}
results={'initial':{'source_summary':summarize(base['sources']['outputs']),'retention_summary':summarize(base['old_language']['outputs'])}}
for arm in ['single','dual']:
    path=OUT/(arm+'.pt');cp=torch.load(path,weights_only=True);model=restore_dual(cp) if arm=='dual' else restore_full_text(cp);model.eval();tok=model._tokenizer
    pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
    outputs={}
    for group,rows in [('retention',data['retention']),('sources',data['test'])]:
        assert [r['prompt'] for r in rows]==[r['prompt'] for r in (base['old_language']['outputs'] if group=='retention' else base['sources']['outputs'])]
        values=[]
        for i,row in enumerate(rows):
            values.append(generate(row));print(json.dumps({'arm':arm,'group':group,'completed':i+1,'exact':values[-1]['exact'],'route':values[-1]['chosen_core']}),flush=True)
            (OUT/(arm+'-'+group+'-partial.json')).write_text(json.dumps(values,ensure_ascii=False,indent=2),encoding='utf-8')
        outputs[group]={'summary':summarize(values),'outputs':values}
    before=base['old_language']['outputs'];after=outputs['retention']['outputs']
    outputs['retention']['summary']['previously_correct_lost']=sum(a['exact'] and not b['exact'] for a,b in zip(before,after))
    results[arm]={'source_summary':outputs['sources']['summary'],'retention_summary':outputs['retention']['summary'],'outputs':outputs,'checkpoint_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'checkpoint_bytes':path.stat().st_size}
    (OUT/'evaluation-partial.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
report={'results':results,'protocol':protocol,'training':json.loads((OUT/'TRAINING_DONE.json').read_text(encoding='utf-8')),'deployed':False,'scope':'One input, one routed answer from two internally independent cores. Initial weights identical. Matched single continuation, 40 batches, one seed. Previously used comparative holdout; no claim of universal improvement.'}
(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({arm:{k:v for k,v in r.items() if k.endswith('summary')} for arm,r in results.items()}),flush=True)
