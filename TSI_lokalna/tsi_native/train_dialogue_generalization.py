"""Control learning using generated training answers; no held-out exam loop."""
from pathlib import Path
import sys,ast,json,random,time
import torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from dialogue_readout import DialogueReadout,hidden,answer
from learning_controller import LearningController
torch.set_num_threads(2);torch.manual_seed(202610213);rng=random.Random(202610213)
O=W/'open-dialogue-2026-10-21';R=O/'generalization-2026-10-22-v1';R.mkdir(exist_ok=True)
if (R/'protocol.json').exists():raise RuntimeError('Preserve run')
cp=torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu');model=restore_joint(cp)
for p in model.parameters():p.requires_grad_(False)
model.eval();tok=model._tokenizer
bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
P=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/web_learning_loop')))
sys.path.insert(0,str(P))
from source_quality import audit_rows
extra=json.loads((W/'dialogue-generalization-data-20261022.json').read_text(encoding='utf-8'))
d=json.loads((P/'curated.json').read_text(encoding='utf-8'))
web,rejected=audit_rows(json.loads((P/'web_rows.json').read_text(encoding='utf-8')))
for row in web:row['kind']='authored_dialogue'
d['train']+=web+extra['train']
c=torch.load(P/'accepted.pt',weights_only=True,map_location='cpu')
import hashlib
(R/'source.json').write_text(json.dumps({'checkpoint_sha256':hashlib.sha256((P/'accepted.pt').read_bytes()).hexdigest(),'held_out_prompts':[r['prompt'] for r in extra['held_out']],'train_variants':len(extra['train']),'rejected_web_rows':len(rejected)},ensure_ascii=False,indent=2),encoding='utf-8')
bad={r['row']['prompt'] for r in rejected}
protected={q:0 for q in json.loads((P/'memory.json').read_text(encoding='utf-8')) if q not in bad}
forgotten=extra['train']
readout=DialogueReadout(c['width'],c['vocab'],model.cores[1].base.output.weight);readout.load_state_dict(c['weights'])
# Share the exact cache and masked language objective with the preceding run.
tree=ast.parse((W/'train_dialogue_readout.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('cache','loss')],type_ignores=[]),'training_helpers','exec'))
cached=cache(d['train'])
anchors=[i for i,r in enumerate(d['train']) if r['prompt'] in protected]
mandatory=[i for i,r in enumerate(d['train']) if r['prompt'] in {x['prompt'] for x in forgotten}]
assert mandatory
indices=[i for i,r in enumerate(d['train']) if r['kind']=='authored_dialogue']
assert len(indices)>len(anchors)
feedback_rows=[d['train'][i] for i in indices]
def distance(a,b):
    previous=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        row=[i]
        for j,y in enumerate(b,1):row.append(min(row[-1]+1,previous[j]+1,previous[j-1]+(x!=y)))
        previous=row
    return previous[-1]/max(1,len(a),len(b))
@torch.inference_mode()
def feedback():
    readout.eval();nll=float(loss([cached[i] for i in indices]));outputs=[]
    for r in feedback_rows:
        text=answer(model,readout,r['prompt'],min(100,len(tok.encode(r['answer']).ids)+10))
        error=distance(tok.encode(text).ids,tok.encode(r['answer']).ids)
        outputs.append({'prompt':r['prompt'],'expected':r['answer'],'generated':text,'error':error})
    error=sum(r['error'] for r in outputs)/len(outputs)
    return error,outputs
optimizer=torch.optim.AdamW(readout.parameters(),lr=5e-5,weight_decay=.01)
held_before=[dict(r,generated=answer(model,readout,r['prompt'],100)) for r in extra['held_out']]
(R/'held_before.json').write_text(json.dumps(held_before,ensure_ascii=False,indent=2),encoding='utf-8')
score,initial=feedback();controller=LearningController(readout,optimizer,score,max_lr=5e-5);retained_outputs=initial
assert all(r['error']==0 for r in initial if r['prompt'] in protected),'Protected source already degraded'
protocol={'mode':'repair_before_rollback_curriculum','held_out_tests_used':False,'training_feedback_examples':len(indices),'preserved_anchor_examples':len(anchors),'update_window_steps':10,'max_windows':8,'max_seconds':900,'rollback':'weights + Adam moments + torch RNG, then halve learning rate','score':'token edit distance of generated teaching responses; NLL does not decide acceptance','guard':'Original four anchor errors must each stay <= 0.10; total exact teaching replies must not decrease. Unmastered replies may change if aggregate improves.','repair':'Up to 20 repair steps on harmed mastered examples and weakest new examples before rollback','shared_core_frozen':True,'deployed':False}
protocol.update(mode='resumed_rehearsal_short_updates_nearest_unmastered',guard='Every previously mastered response must keep token error <= 0.10; exact response count cannot decrease.',mandatory_rehearsal_prompts=[d['train'][i]['prompt'] for i in mandatory],starting_lr=5e-5)
(R/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');print(json.dumps(protocol),flush=True)
history=[];start=time.monotonic()
for window in range(1,9):
    if (R/'STOP').exists() or time.monotonic()-start>=900:break
    # Prioritize currently weak replies while rehearsing previously learned ones.
    difficult=sorted((j for j in range(len(indices)) if retained_outputs[j]['error']>0),key=lambda j:retained_outputs[j]['error'])
    focus=[indices[j] for j in difficult[:8]]
    controller.begin()
    for step in range(10):
        readout.train();batch=[cached[i] for i in rng.choices(focus,k=2)+rng.choices(anchors,k=2)+rng.choices(mandatory,k=1)]+rng.choices(cached,k=1);value=loss(batch)
        if not torch.isfinite(value):raise RuntimeError('Nonfinite objective; last saved checkpoint preserved')
        optimizer.zero_grad(set_to_none=True);value.backward();torch.nn.utils.clip_grad_norm_(readout.parameters(),1);optimizer.step()
    observed,outputs=feedback()
    anchor_positions=[indices.index(i) for i in anchors]
    mastered_before=sum(p['error']==0 for p in retained_outputs)
    def acceptable(current):
        return all(r['error']==0 for r in current if r['prompt'] in protected) and sum(p['error']==0 for p in current)>=mastered_before
    repair_steps=0
    if not acceptable(outputs):
        harmed=[indices[j] for j,(p,n) in enumerate(zip(retained_outputs,outputs)) if (p['error']==0 and n['error']>0) or (j in anchor_positions and n['error']>.10)]
        if harmed:
            old_lr=optimizer.param_groups[0]['lr']
            for g in optimizer.param_groups:g['lr']=old_lr*.5
            for _ in range(20):
                readout.train();value=loss([cached[i] for i in rng.choices(harmed,k=3)+rng.choices(focus,k=1)])
                if not torch.isfinite(value):raise RuntimeError('Nonfinite repair objective')
                optimizer.zero_grad(set_to_none=True);value.backward();torch.nn.utils.clip_grad_norm_(readout.parameters(),1);optimizer.step();repair_steps+=1
            for g in optimizer.param_groups:g['lr']=old_lr
            observed,outputs=feedback()
    guard=acceptable(outputs)
    event=controller.finish(observed,constraints_ok=guard)
    if event['accepted']:
        retained_outputs=outputs
        for r in outputs:
            if r['error']==0:protected.setdefault(r['prompt'],window)
        anchors=[i for i,r in enumerate(d['train']) if r['prompt'] in protected]
    event.update(window=window,seconds=round(time.monotonic()-start,1),repair_steps=repair_steps,exact_replies=sum(p['error']==0 for p in outputs),outputs=outputs)
    history.append(event)
    (R/'history.json').write_text(json.dumps(history,ensure_ascii=False,indent=2),encoding='utf-8')
    checkpoint={**c,'weights':readout.state_dict(),'training_mode':'controlled_curriculum','window':window}
    torch.save(checkpoint,R/'candidate.tmp');(R/'candidate.tmp').replace(R/'candidate.pt')
    torch.save({'optimizer':optimizer.state_dict(),'torch_rng':torch.get_rng_state(),'python_rng':rng.getstate(),'window':window},R/'resume.tmp');(R/'resume.tmp').replace(R/'resume.pt')
    (R/'status.json').write_text(json.dumps({'running':True,'window':window,'accepted':controller.accepted,'rolled_back':controller.rejected,'retained_error':controller.score,'mastered_teaching_examples':sum(r['error']==0 for r in retained_outputs),'teaching_examples':len(indices),'last_outputs':retained_outputs},ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in event.items() if k!='outputs'}),flush=True)
    if controller.optimizer.param_groups[0]['lr']<=controller.min_lr:break
final_score,final=feedback()
report={'protocol':protocol,'initial_score':score,'final_score':final_score,'initial_outputs':initial,'final_outputs':final,'history':history,'core_weights_unchanged':all(torch.equal(v,cp['weights'][k]) for k,v in model.state_dict().items()),'deployed':False,'limits':'These are feedback examples used during learning; improvement here does not establish general conversation quality.'}
(R/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'final_score':final_score,'accepted':controller.accepted,'rolled_back':controller.rejected}),flush=True)
(R/'status.json').write_text(json.dumps({'running':False,'completed':True,'windows':len(history),'retained_error':final_score,'mastered_teaching_examples':sum(r['error']==0 for r in final),'teaching_examples':len(indices),'deployed':False},indent=2),encoding='utf-8')

held_after=[dict(r,generated=answer(model,readout,r['prompt'],100)) for r in extra['held_out']]
(R/'held_after.json').write_text(json.dumps(held_after,ensure_ascii=False,indent=2),encoding='utf-8')
