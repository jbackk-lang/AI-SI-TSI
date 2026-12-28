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
O=W/'open-dialogue-2026-10-21';R=O/'controlled-readout-v2';R.mkdir(exist_ok=True)
if (R/'protocol.json').exists():raise RuntimeError('Preserve run')
cp=torch.load(W/'joint-rehearsal-protected-v1/candidate.pt',weights_only=True,map_location='cpu');model=restore_joint(cp)
for p in model.parameters():p.requires_grad_(False)
model.eval();tok=model._tokenizer
bos,user,assistant,eos=[tok.token_to_id(s) for s in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
d=json.loads((O/'curated.json').read_text(encoding='utf-8'))
c=torch.load(O/'causal-readout-v1/candidate.pt',weights_only=True,map_location='cpu')
readout=DialogueReadout(c['width'],c['vocab'],model.cores[1].base.output.weight);readout.load_state_dict(c['weights'])
# Share the exact cache and masked language objective with the preceding run.
tree=ast.parse((W/'train_dialogue_readout.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('cache','loss')],type_ignores=[]),'training_helpers','exec'))
cached=cache(d['train'])
indices=[i for i,r in enumerate(d['train']) if r['kind']=='authored_dialogue' and 10<=len(tok.encode(r['answer']).ids)<=35][:4]
assert len(indices)==4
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
        text=answer(model,readout,r['prompt'],40)
        error=distance(tok.encode(text).ids,tok.encode(r['answer']).ids)
        outputs.append({'prompt':r['prompt'],'expected':r['answer'],'generated':text,'error':error})
    error=sum(r['error'] for r in outputs)/len(outputs)
    return error,outputs
optimizer=torch.optim.AdamW(readout.parameters(),lr=3e-4,weight_decay=.01)
score,initial=feedback();controller=LearningController(readout,optimizer,score,max_lr=3e-4);retained_outputs=initial
protocol={'mode':'closed_loop_training_feedback','held_out_tests_used':False,'training_feedback_examples':4,'update_window_steps':40,'max_windows':4,'rollback':'weights + Adam moments + torch RNG, then halve learning rate','score':'token edit distance of generated teaching responses; NLL does not decide acceptance','per_response_guard':'No teaching response may increase normalized token edit error by more than 0.05 per window.','shared_core_frozen':True,'deployed':False}
(R/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8');print(json.dumps(protocol),flush=True)
history=[];start=time.monotonic()
for window in range(1,5):
    controller.begin()
    for step in range(40):
        readout.train();batch=[cached[i] for i in rng.choices(indices,k=3)]+rng.choices(cached,k=1);value=loss(batch)
        optimizer.zero_grad(set_to_none=True);value.backward();torch.nn.utils.clip_grad_norm_(readout.parameters(),1);optimizer.step()
    observed,outputs=feedback()
    guard=all(n['error']<=p['error']+.05 for n,p in zip(outputs,retained_outputs))
    event=controller.finish(observed,constraints_ok=guard)
    if event['accepted']:retained_outputs=outputs
    event.update(window=window,seconds=round(time.monotonic()-start,1),outputs=outputs)
    history.append(event)
    (R/'history.json').write_text(json.dumps(history,ensure_ascii=False,indent=2),encoding='utf-8')
    torch.save({**c,'weights':readout.state_dict(),'training_mode':'controlled_feedback','window':window},R/'candidate.pt')
    print(json.dumps({k:v for k,v in event.items() if k!='outputs'}),flush=True)
    if controller.optimizer.param_groups[0]['lr']<=controller.min_lr:break
final_score,final=feedback()
report={'protocol':protocol,'initial_score':score,'final_score':final_score,'initial_outputs':initial,'final_outputs':final,'history':history,'core_weights_unchanged':all(torch.equal(v,cp['weights'][k]) for k,v in model.state_dict().items()),'deployed':False,'limits':'These are feedback examples used during learning; improvement here does not establish general conversation quality.'}
(R/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'final_score':final_score,'accepted':controller.accepted,'rolled_back':controller.rejected}),flush=True)
