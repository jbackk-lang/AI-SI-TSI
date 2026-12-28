"""Bounded first sentence lesson with all neural weights trainable."""
import argparse,hashlib,itertools,json,os,random,time
from pathlib import Path
import torch
from torch.nn import functional as F
from tsi_clean_core import CleanTSI,BOS,EOS,SEP,PAD,encode
from tsi_clean_curriculum import binary_truth
from tsi_sentence_foundation import sentence_lessons
from tsi_protected_update import ProtectedNeuralUpdate

torch.set_num_threads(2);torch.manual_seed(271029);rng=random.Random(271029)
W=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--run',required=True);parser.add_argument('--steps',type=int,default=48)
args=parser.parse_args()
assert 1<=args.steps<=256 and all(c.isalnum() or c=='-' for c in args.run)
R=W/args.run;R.mkdir(exist_ok=False)
from tsi_learning_lineage import training_head,publish_training_head
p,active=training_head(W)
assert hashlib.sha256(p.read_bytes()).hexdigest()==active['sha256']
ck=torch.load(p,map_location='cpu',weights_only=True)
m=CleanTSI(**ck['config']);m.load_state_dict(ck['weights']);m.eval()
previous_step=ck.get('step',0)
if 'learning_state' in ck:
    rng.setstate(ck['learning_state']['sampler_rng_state'])
    torch.set_rng_state(ck['learning_state']['torch_rng_state'])
def save_checkpoint(step):
    payload=dict(format='tsi_clean_core_v1',config=m.config,weights=m.state_dict(),step=previous_step+step,
        rule_hashes=m.rules.hashes,learning_state=dict(sampler_rng_state=rng.getstate(),torch_rng_state=torch.get_rng_state()))
    temporary=R/'working.tmp.pt';torch.save(payload,temporary);temporary.replace(R/'working.pt')
    publish_training_head(W,R/'working.pt',p,'sentence_foundation',previous_step+step)
data=sentence_lessons()
old=[]
for mode,ops,values in [('ternary',('BUF',),'TFU'),('binary',('BUF','NOT','AND','OR'),'TF')]:
    for op in ops:
        pairs=[(a,None) for a in values] if op in ('BUF','NOT') else itertools.product(values,repeat=2)
        for a,b in pairs:old.append(dict(text=f'LOGIC {mode} {op} {a}'+(' '+b if b else ''),answer=a if op=='BUF' else binary_truth(op,a,b)))
def write(name,value):(R/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
def log(value):
    with (R/'progress.log').open('a',encoding='utf-8') as f:f.write(json.dumps(value,ensure_ascii=False)+'\n')
    print(json.dumps(value,ensure_ascii=False),flush=True)
def pack(rows):
    ss=[[BOS]+m.source_tokens(r['text'])+[SEP] for r in rows];aa=[encode(r['answer']) for r in rows]
    src=torch.full((len(rows),max(map(len,ss))),PAD,dtype=torch.long)
    prefix=torch.full((len(rows),max(map(len,aa))+1),PAD,dtype=torch.long);target=torch.full_like(prefix,-100)
    for i,(s,a) in enumerate(zip(ss,aa)):
        src[i,:len(s)]=torch.tensor(s);prefix[i,:len(a)+1]=torch.tensor([BOS]+a);target[i,:len(a)+1]=torch.tensor(a+[EOS])
    return src,prefix,target
def loss(batch):
    src,prefix,target=batch;logits=m(src,prefix)
    per_token=F.cross_entropy(logits.transpose(1,2),target,ignore_index=-100,reduction='none')
    return (per_token.sum(1)/(target!=-100).sum(1)).mean()
old_batch=pack(old)
@torch.no_grad()
def old_preserved():
    src,prefix,target=old_batch
    return bool((m(src,prefix).argmax(-1)==target).all())
@torch.no_grad()
def assess(rows):
    outputs=[]
    for row in rows:
        out=m.generate_raw(row['text'],max_tokens=48)
        outputs.append(dict(input=row['text'],expected=row['answer'],answer=out['text'],termination=out['termination'],
            exact=out['text']==row['answer'] and out['termination']=='model_eos',
            truth_symbol_only=out['text'].strip() in ('T','F','U')))
    return dict(exact=sum(r['exact'] for r in outputs),total=len(outputs),truth_symbol_only=sum(r['truth_symbol_only'] for r in outputs),outputs=outputs)
assert old_preserved()
write('curriculum.json',data)
write('protocol.json',dict(stage='first short sentence production, four intents only',
    source_sha256=active['sha256'],source_checkpoint=str(p.relative_to(W)),source_step=previous_step,all_neural_parameters_trainable=True,
    old_semantic_training_cases=len(old),training_rows=len(data['train']),dev_rows=len(data['dev']),held_rows=len(data['held']),
    max_updates=args.steps,wall_seconds=900,output_rule_substitution=False,inference_response_templates=False,
    method='supervised byte generation with protected updates',production_changed=False))
state=dict(status='training_sentence_foundation',current_run=R.name,training_pid=os.getpid(),
    current_focus='short_Polish_sentences',all_neural_parameters_trainable=True,production_changed=False)
(W/'CIAGLY_TRENING_TSI.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
write('baseline.json',assess(data['dev']))
update=ProtectedNeuralUpdate(m.parameters(),rate=.02,rehearsal_weight=.2,max_backtracks=6)
start=time.monotonic();accepted=0
for step in range(1,args.steps+1):
    if (W/'STOP_CIAGLEGO_TRENINGU_TSI').exists() or (R/'STOP').exists():break
    # Two intents per microbatch; no test text enters the optimizer.
    intents=rng.sample(sorted({r['intent'] for r in data['train']}),2)
    rows=[rng.choice([r for r in data['train'] if r['intent']==intent]) for intent in intents]
    batch=pack(rows)
    event=update.step(lambda:loss(batch),lambda:loss(old_batch),old_preserved)
    accepted+=event['accepted']
    if step%4==0:log(dict(phase='sentence_training',step=step,accepted_total=accepted,**event,seconds=round(time.monotonic()-start,1)))
    if step%16==0:
        save_checkpoint(step)
        sample=assess(data['dev'][:2]);write('sample.json',dict(step=step,**sample))
        log(dict(phase='sentence_sample',step=step,answers=[r['answer'] for r in sample['outputs']]))
        time.sleep(15)
    if time.monotonic()-start>=900:break
dev=assess(data['dev']);held=assess(data['held'])
write('assessment.json',dict(step=step,dev=dev,held=held,old_semantics_preserved=old_preserved(),qualified=False,
    note='Sentence foundation only. Free conversation needs separate evaluation.'))
save_checkpoint(step)
state.update(status='sentence_foundation_finished_review_needed',training_pid=None)
(W/'CIAGLY_TRENING_TSI.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
log(dict(phase='finished',step=step,dev_exact=dev['exact'],dev_total=dev['total'],held_exact=held['exact'],held_total=held['total'],old_semantics_preserved=old_preserved()))
