from pathlib import Path
import sys,json,time,torch,statistics
W=Path(__file__).resolve().parent
ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
sys.path.insert(0,str(ROOT))
from dual_task_head_v3 import restore_task_head_v3 as restore_task_head
from tsi_shared.unified import restore
torch.set_num_threads(2)
O=W/'dual-task-head-v3-2026-10-22'
cp=torch.load(O/'candidate.pt',weights_only=True,map_location='cpu');model=restore_task_head(cp)
parent=restore(torch.load(ROOT/'tsi_shared/artifacts/shared_evidence/model.pt',weights_only=True,map_location='cpu'))
datasets=[('shared-v2',ROOT/'training/shared-evidence-v2-2026-10-20/data.json',False),('shared',ROOT/'training/shared-evidence-2026-10-20/data.json',False),('context',ROOT/'training/context-transformer-2026-10-18/run/data.json',True)]
report={'sets':[],'deployed':False,'scope':'Historical compatibility and retention, not a blind language-understanding benchmark'}
def tensor(rows,legacy):
    x=torch.zeros(len(rows),max(1,max(len(r['facts']) for r in rows)),4)
    for i,r in enumerate(rows):
        q=r['query']
        for j,f in enumerate(r['facts']):
            if legacy:
                aa,bb,p=f;a,b=q;v=[float(aa==a),float(bb==b),float(p),float(not p)]
            else:v=[float((f['entity'],f['scope'])==(q['entity'],q['scope'])),float((f['relation'],f['value'])==(q['relation'],q['value'])),float(f['positive']),float(not f['positive'])]
            x[i,j]=torch.tensor(v)
    return x
with torch.inference_mode():
    for name,path,legacy in datasets:
        rows=json.loads(path.read_text(encoding='utf-8'))['test'];correct=oldcorrect=retained=0;mistakes=[]
        for i in range(0,len(rows),32):
            part=rows[i:i+32];x=tensor(part,legacy);key='logits' if legacy else 'evidence_logits';y=torch.tensor([r['label'] for r in part])
            a=model(x)[key].argmax(-1);b=parent(x)[key].argmax(-1)
            correct+=int((a==y).sum());oldcorrect+=int((b==y).sum());retained+=int((a==b).sum())
            mistakes.extend({'id':r.get('id',str(i+j)),'expected':int(y[j]),'predicted':int(a[j])} for j,r in enumerate(part) if a[j]!=y[j])
        item={'set':name,'correct':correct,'parent_correct':oldcorrect,'parent_decisions_retained':retained,'total':len(rows),'mistakes':mistakes};report['sets'].append(item);print(json.dumps({k:v for k,v in item.items() if k!='mistakes'}),flush=True)
    sample=torch.tensor([[[1.,1.,1.,0.]],[[1.,1.,0.,1.]],[[0.,1.,1.,0.]],[[1.,1.,1.,0.],[1.,1.,0.,1.]]]) if False else torch.tensor([[[1.,1.,1.,0.]],[[1.,1.,0.,1.]],[[0.,1.,1.,0.]]])
    calls=[0,0];hooks=[]
    def hook(which):
        def count(m,i,o):calls[which]+=1
        return count
    for i,core in enumerate(model.source.cores):hooks.append(core.base.blocks.register_forward_hook(hook(i)))
    model(sample)
    for h in hooks:h.remove()
    report['active_core_calls']=calls
    latency={}
    for name,m in [('previous',parent),('dual',model)]:
        m(sample);values=[]
        for _ in range(15):
            start=time.perf_counter();m(sample);values.append(1000*(time.perf_counter()-start))
        latency[name]=statistics.median(values)
    report['median_batch_ms']=latency
report['qualified']=all(r['correct']==r['total']==r['parent_decisions_retained'] for r in report['sets']) and all(calls)
(O/'qualification.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps({'qualified':report['qualified'],'latency':latency}),flush=True)


