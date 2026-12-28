"""Bounded first sentence lesson with all neural weights trainable."""
import argparse,hashlib,itertools,json,os,random,time
from pathlib import Path
import torch
from torch.nn import functional as F
from tsi_clean_core import CleanTSI,BOS,EOS,SEP,PAD,encode
from tsi_clean_curriculum import binary_truth
from tsi_preschool_words import word_lessons
from tsi_protected_update import ProtectedNeuralUpdate

torch.set_num_threads(2);torch.manual_seed(271029);rng=random.Random(271029)
W=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--run',required=True);parser.add_argument('--steps',type=int,default=48)
parser.add_argument('--stop-supervision',action='store_true')
parser.add_argument('--batch-size',type=int,default=2)
parser.add_argument('--reading-alignment',action='store_true')
parser.add_argument('--source-identity-skip',action='store_true')
parser.add_argument('--optimizer',choices=['sgd','adam'],default='sgd')
parser.add_argument('--wall-seconds',type=int,default=900)
args=parser.parse_args()
assert 60<=args.wall_seconds<=3000
assert 1<=args.steps<=256 and all(c.isalnum() or c=='-' for c in args.run)
R=W/args.run;R.mkdir(exist_ok=False)
from tsi_learning_lineage import training_head,publish_training_head
p,active=training_head(W)
assert hashlib.sha256(p.read_bytes()).hexdigest()==active['sha256']
ck=torch.load(p,map_location='cpu',weights_only=True)
config={**ck['config'],'lexical_context':True,'lexical_context_bytes':256}
if args.source_identity_skip:config['source_identity_skip']=True
m=CleanTSI(**config)
loaded=m.load_state_dict(ck['weights'],strict=False)
expected_missing=['source_identity_gate'] if args.source_identity_skip and 'source_identity_gate' not in ck['weights'] else []
assert loaded.missing_keys==expected_missing and not loaded.unexpected_keys
m.eval()
previous_step=ck.get('step',0)
if 'learning_state' in ck:
    rng.setstate(ck['learning_state']['sampler_rng_state'])
    torch.set_rng_state(ck['learning_state']['torch_rng_state'])
def save_checkpoint(step):
    payload=dict(format='tsi_clean_core_v1',config=m.config,weights=m.state_dict(),step=previous_step+step,
        rule_hashes=m.rules.hashes,learning_state=dict(sampler_rng_state=rng.getstate(),torch_rng_state=torch.get_rng_state()))
    if hasattr(update,'state_dict'):payload['optimizer_state']=update.state_dict()
    payload['training_options']=dict(optimizer=args.optimizer,stop_supervision=args.stop_supervision,reading_alignment=args.reading_alignment,batch_size=args.batch_size)
    temporary=R/'working.tmp.pt';torch.save(payload,temporary);temporary.replace(R/'working.pt')
    publish_training_head(W,R/'working.pt',p,'short_word_readout',previous_step+step)
data=word_lessons()
assert 1<=args.batch_size<=len(data['train'])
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
    src,prefix,target=batch
    alignment=None
    if args.reading_alignment and batch is not old_batch:
        from tsi_reading_alignment import ReadingAlignment
        with ReadingAlignment(m.decoder.layers[-1].multihead_attn) as lesson:
            logits=m(src,prefix)
            alignment=lesson.loss(src,target,encode('PYTANIE\n'))
    else:
        logits=m(src,prefix)
    per_token=F.cross_entropy(logits.transpose(1,2),target,ignore_index=-100,reduction='none')
    objective=(per_token.sum(1)/(target!=-100).sum(1)).mean()
    if args.stop_supervision and batch is not old_batch:
        from tsi_stop_supervision import stop_continue_loss
        objective=objective+stop_continue_loss(logits,target,EOS)
    if alignment is not None:objective=objective+.2*alignment
    return objective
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
for split,rows in data.items():
    for row in rows:
        m.source_tokens(row['text'])
        evidence=m.last_lexical_evidence
        assert any(e['lemma'].casefold()==row['answer'].casefold() for e in evidence['evidence']),'Missing lexical input: '+row['text']
write('curriculum.json',data)
write('protocol.json',dict(stage='preschool: short word readout, dictionary and morphology connected',
    source_sha256=active['sha256'],source_checkpoint=str(p.relative_to(W)),source_step=previous_step,all_neural_parameters_trainable=True,
    old_semantic_training_cases=len(old),training_rows=len(data['train']),dev_rows=len(data['dev']),held_rows=len(data['held']),
    max_updates=args.steps,wall_seconds=args.wall_seconds,output_rule_substitution=False,inference_response_templates=False,
    method='supervised byte generation with protected updates',optimizer=args.optimizer,stop_continue_supervision=args.stop_supervision,
    decoding_token_masks_added=False,training_only_reading_alignment=args.reading_alignment,source_identity_skip=config.get('source_identity_skip',False),batch_size=args.batch_size,production_changed=False))
state=dict(status='training_word_foundation',current_run=R.name,training_pid=os.getpid(),
    current_focus='short_word_readout',all_neural_parameters_trainable=True,production_changed=False)
(W/'CIAGLY_TRENING_TSI.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
write('baseline.json',assess(data['dev']))
if args.optimizer=='adam':
    from tsi_protected_adam import ProtectedAdamUpdate
    update=ProtectedAdamUpdate(m.parameters(),rate=1e-4,rehearsal_weight=.2,max_backtracks=8)
    if ck.get('optimizer_state'):update.load_state_dict(ck['optimizer_state'])
else:
    assert not ck.get('optimizer_state'),'Resume saved adaptive optimizer with --optimizer adam'
    update=ProtectedNeuralUpdate(m.parameters(),rate=.02,rehearsal_weight=.2,max_backtracks=6)
start=time.monotonic();accepted=0;completed=0
for step in range(1,args.steps+1):
    if (W/'STOP_CIAGLEGO_TRENINGU_TSI').exists() or (R/'STOP').exists():break
    # Balanced complete-word batches are optional; held-out text never enters updates.
    rows=rng.sample(data['train'],args.batch_size)
    batch=pack(rows)
    event=update.step(lambda:loss(batch),lambda:loss(old_batch),old_preserved)
    accepted+=event['accepted'];completed=step
    if step%4==0:log(dict(phase='word_training',step=step,accepted_total=accepted,**event,seconds=round(time.monotonic()-start,1),source_identity_gate=float(m.source_identity_gate.detach().tanh()) if m.source_identity_gate is not None else None))
    if step%16==0:
        save_checkpoint(step)
        sample=assess(data['dev'][:2]);known=assess(data['train']);write('sample.json',dict(step=step,known_word_retention=known,**sample))
        log(dict(phase='word_sample',step=step,answers=[r['answer'] for r in sample['outputs']],known_word_exact=known['exact'],known_word_answers=[r['answer'] for r in known['outputs']]))
        time.sleep(15)
    if time.monotonic()-start>=args.wall_seconds:break
step=completed
retention=assess(data['train']);dev=assess(data['dev']);held=assess(data['held'])
write('assessment.json',dict(step=step,training_word_retention=retention,dev=dev,held=held,old_semantics_preserved=old_preserved(),qualified=False,
    note='Word reading only. Meanings, inflection and conversation are later stages.'))
save_checkpoint(step)
state.update(status='word_foundation_finished_review_needed',training_pid=None)
(W/'CIAGLY_TRENING_TSI.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
log(dict(phase='finished',step=step,dev_exact=dev['exact'],dev_total=dev['total'],held_exact=held['exact'],held_total=held['total'],old_semantics_preserved=old_preserved()))
