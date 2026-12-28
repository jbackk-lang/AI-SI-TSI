"""One generic hint to one activation branch, without learning or answer leakage."""
from pathlib import Path
import json,sys,torch,hashlib
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from full_text_source import FullTextSource
torch.set_num_threads(2)
OUT=W/'half-hint-v1';OUT.mkdir(exist_ok=True)
cp=torch.load(W/'joint-core-training-v1/joint.pt',weights_only=True)
rows=json.loads((W/'dual-correction-curriculum-v1/dataset.json').read_text(encoding='utf-8'))['previous_test']
hint='\nWskazówka: Sprawdź, czy odpowiedź zaczyna się od pełnego imienia ze źródła. Nie pomijaj początku imienia ani zdania.'
def fingerprint(model):
    h=hashlib.sha256()
    for n,v in model.state_dict().items():h.update(n.encode());h.update(v.detach().cpu().numpy().tobytes())
    return h.hexdigest()
def attach(model,target):
    extra=model._tokenizer.encode(hint).ids
    def represented(core,tokens,prefixes,groups,inject):
        if not inject:return FullTextSource.represent(core,tokens,prefixes,groups)
        if len(tokens)!=1:raise ValueError('Probe uses one conversation at a time')
        p=int(prefixes[0]);n=len(extra)
        extended=torch.cat((tokens[:,:p-1],tokens.new_tensor([extra]),tokens[:,p-1:]),1)
        eg=torch.cat((groups[:,:p-1],groups.new_zeros((1,n)),groups[:,p-1:]),1)
        if extended.shape[1]>model.config['context']:raise ValueError('Hint exceeds context; no truncation')
        _,h=FullTextSource.represent(core,extended,prefixes+n,eg)
        alignment=torch.arange(tokens.shape[1],device=tokens.device)
        alignment=torch.where(alignment>=p-1,alignment+n,alignment)
        h=h[:,alignment]
        return core.base.output(h),h
    def combined(tokens,prefixes,groups):
        _,first=represented(model.cores[0],tokens,prefixes,groups,target==0)
        _,second=represented(model.cores[1],tokens,prefixes,groups,target==1)
        alpha=model.sync_logit.sigmoid();h=(1-alpha)*second+alpha*first
        return model.cores[1].base.output(h),h
    model.cores[1].represent=combined
summary={}
for arm,target in [('baseline',None),('hint_to_first',0),('hint_to_second',1)]:
    model=restore_joint(cp);before=fingerprint(model)
    if target is not None:attach(model,target)
    outputs=[]
    for i,r in enumerate(rows):
        a=model.answer(r['prompt'],max_new_tokens=110)
        outputs.append({**r,**a,'exact':a['text'].strip()==r['answer'].strip()})
        print(json.dumps({'arm':arm,'case':i+1,'exact':outputs[-1]['exact']}),flush=True)
        (OUT/(arm+'.json')).write_text(json.dumps(outputs,ensure_ascii=False,indent=2),encoding='utf-8')
    assert before==fingerprint(model),'Probe changed weights'
    summary[arm]={'correct':sum(r['exact'] for r in outputs),'n':len(outputs),'weights_unchanged':True}
base=json.loads((OUT/'baseline.json').read_text(encoding='utf-8'))
for arm in ('hint_to_first','hint_to_second'):
    outputs=json.loads((OUT/(arm+'.json')).read_text(encoding='utf-8'))
    summary[arm]['repaired_cases']=[i+1 for i,(a,b) in enumerate(zip(base,outputs)) if not a['exact'] and b['exact']]
    summary[arm]['lost_cases']=[i+1 for i,(a,b) in enumerate(zip(base,outputs)) if a['exact'] and not b['exact']]
report={'hint':hint.strip(),'method':'Hint is present only in the specified core representation. Hidden positions are causally realigned to original prompt/answer slots before the shared decoder. No expected answer, source label or weight update is supplied.','summary':summary,'deployed':False}
(OUT/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(report,ensure_ascii=True),flush=True)
