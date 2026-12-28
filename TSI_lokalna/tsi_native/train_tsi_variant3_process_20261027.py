"""Six-update diagnostic lesson, one current lineage, no automatic rollout."""
import argparse,itertools,json,os,random,time
from pathlib import Path
import torch
from torch.nn import functional as F
from tsi_clean_core import CleanTSI,BOS,EOS,SEP,PAD,encode
from tsi_clean_curriculum import binary_truth
from tsi_learning_lineage import training_head,publish_training_head
from tsi_protected_adam import ProtectedAdamUpdate

W=Path(__file__).resolve().parent
parser=argparse.ArgumentParser();parser.add_argument('--run',required=True);parser.add_argument('--language-hard-guard',action='store_true');parser.add_argument('--alignment',action='store_true');args=parser.parse_args()
assert all(c.isalnum() or c=='-' for c in args.run)
R=W/args.run
state=json.loads((W/'CIAGLY_TRENING_TSI.json').read_text(encoding='utf-8'))
assert state.get('training_pid') is None,'Another training process owns the state'
R.mkdir(exist_ok=False)
torch.set_num_threads(2)
p,head=training_head(W)
ck=torch.load(p,map_location='cpu',weights_only=True)
m=CleanTSI(**ck['config']);m.load_state_dict(ck['weights']);m.eval()
rng=random.Random();rng.setstate(ck['learning_state']['sampler_rng_state'])
torch.set_rng_state(ck['learning_state']['torch_rng_state'])
update=ProtectedAdamUpdate(m.parameters(),rate=1e-4)
if ck.get('optimizer_state'):update.load_state_dict(ck['optimizer_state'])
archive=W/'end-to-end-consolidation-20261023-v3/dataset.json'
archived=json.loads(archive.read_text(encoding='utf-8'))
facts=[dict(text=r['prompt'],answer=r['answer'],kind=r['kind']) for r in archived['guard'] if r['kind']=='fact']
validation=[r for i,r in enumerate(facts) if i%5==0]
data=dict(train=[r for i,r in enumerate(facts) if i%5!=0],dev=validation[:4],held=validation[4:])
assert all(len(r['answer'].encode('utf-8'))<128 for split in data.values() for r in split)
assert not {r['text'] for r in data['train']}&{r['text'] for r in data['dev']+data['held']}
rows=data['train']

formal=[]
for mode,ops,values in [('ternary',('BUF',),'TFU'),('binary',('BUF','NOT','AND','OR'),'TF')]:
    for op in ops:
        for a,b in ([(a,None) for a in values] if op in ('BUF','NOT') else itertools.product(values,repeat=2)):
            formal.append(dict(text=f'LOGIC {mode} {op} {a}'+(' '+b if b else ''),answer=a if op=='BUF' else binary_truth(op,a,b)))
reading=[]

def pack(items):
    sources=[];positions=[]
    for row in items:
        tokens=m.source_tokens(row['text'],row.get('request'),enrich_lexicon=False);sources.append([BOS]+tokens+[SEP])
        if row.get('request'):
            span=next(v for v in m.last_lexical_evidence['record_spans'] if v.get('text',v['word'])==row['answer'])
            positions.append(list(range(span['word_byte_start']+1,span['word_byte_end']+1)))
        else:positions.append(None)
    answers=[encode(r['answer']) for r in items]
    src=torch.full((len(items),max(map(len,sources))),PAD,dtype=torch.long)
    prefix=torch.full((len(items),max(map(len,answers))+1),PAD,dtype=torch.long)
    target=torch.full_like(prefix,-100)
    for i,(s,a) in enumerate(zip(sources,answers)):
        src[i,:len(s)]=torch.tensor(s);prefix[i,:len(a)+1]=torch.tensor([BOS]+a);target[i,:len(a)+1]=torch.tensor(a+[EOS])
    return src,prefix,target,positions

def loss(batch):
    s,prefix,t,positions=batch
    aligned=None
    if args.alignment and all(p is not None for p in positions):
        from tsi_reading_alignment import ReadingAlignment
        with ReadingAlignment(m.decoder.layers[-1].multihead_attn) as teacher:
            logits=m(s,prefix);aligned=teacher.loss_at_positions(s,t,positions)
    else:logits=m(s,prefix)
    per=F.cross_entropy(logits.transpose(1,2),t,ignore_index=-100,reduction='none')
    weights=(t!=-100).to(per.dtype);weights[:,:2]*=2
    objective=(per.mul(weights).sum(1)/weights.sum(1)).mean()
    return objective+(.2*aligned if aligned is not None else 0)

old_batches=[pack(formal)]
@torch.no_grad()
def retained():
    checked=old_batches if args.language_hard_guard else old_batches[:1]
    return all(bool(((m(s,prefix).argmax(-1)==t)|(t==-100)).all()) for s,prefix,t,_ in checked)

def assess(items):
    results=[]
    for row in items:
        out=m.generate_raw(row['text'],128,lexical_request=row.get('request'),enrich_lexicon=False)
        results.append(dict(input=row['text'],request=row.get('request'),expected=row['answer'],**out,
            exact=out['text']==row['answer'] and out['termination']=='model_eos'))
    return dict(exact=sum(r['exact'] for r in results),total=len(results),outputs=results)

assert retained(),'Prior correct skills must be retained before the pilot'
before=assess(data['dev'])
protocol=dict(source=head,lesson='Variant 3 replay on the current core: full natural factual replies; person/property/time binding',
    max_updates=64,max_seconds=600,train_cases=len(rows),dev_cases=len(data['dev']),held_cases=len(data['held']),all_neural_parameters_trainable=True,
    protected_logic_cases=15,observed_prior_readouts=0,language_hard_guard=args.language_hard_guard,optimizer_state_resumed=bool(ck.get('optimizer_state')),
    tool_selection_trained=False,answer_substitution=False,auxiliary_alignment=args.alignment,alignment_source='retrieved word field, not the question position',
    pilot_allowed_during_diagnostic_hold=True,automatic_continuation=False,other_module_rollout_allowed=False)
(R/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')
state.update(status='training_variant3_process',current_focus='basic_relations',current_run=R.name,training_pid=os.getpid(),
    next_action='Variant 3 historical full-reply process, first person/property/time binding stage; at most 64 updates / 600 seconds.')
(W/'CIAGLY_TRENING_TSI.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
protocol.update(historical_variant=3,historical_source=str(archive.relative_to(W)),historical_source_sha256=__import__('hashlib').sha256(archive.read_bytes()).hexdigest(),natural_input_preserved=True,inline_dictionary_definitions_added=False,full_reply_targets=True,batch_size=2,later_social_data='joint-dialogue-training-20261026-social-v3/data.json')
(R/'protocol.json').write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')
(R/'dataset.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
events=[];start=time.monotonic()
try:
    for step in range(1,65):
        batch=pack(rng.sample(rows,2))
        event=update.step(lambda:loss(batch),lambda:sum(loss(b) for b in old_batches)/len(old_batches),retained)
        events.append(dict(step=step,**event,seconds=round(time.monotonic()-start,2)))
        with (R/'progress.log').open('a',encoding='utf-8') as f:f.write(json.dumps(events[-1])+'\n')
        print(json.dumps(events[-1]),flush=True)
        if not event['accepted']:break
        if step%8==0:
            sample=assess(data['dev'])
            (R/'sample.json').write_text(json.dumps(dict(step=step,**sample),ensure_ascii=False,indent=2),encoding='utf-8')
            if sample['exact']==sample['total']:break
        if time.monotonic()-start>=600:break
    after=assess(data['dev']);held=assess(data['held']);old=assess(formal+reading)
    step=len(events)
    payload=dict(format='tsi_clean_core_v1',config=m.config,weights=m.state_dict(),step=ck['step']+step,
        rule_hashes=m.rules.hashes,optimizer_state=update.state_dict(),
        learning_state=dict(sampler_rng_state=rng.getstate(),torch_rng_state=torch.get_rng_state()),
        training_options=dict(optimizer='adam',lesson='variant3_fact_binding',automatic_continuation=False))
    torch.save(payload,R/'working.tmp.pt');(R/'working.tmp.pt').replace(R/'working.pt')
    publish_training_head(W,R/'working.pt',p,'variant3_fact_binding',payload['step'])
    result=dict(before=before,after=after,held=held,prior_probes=old,protected_logic_exact=sum(r['exact'] for r in old['outputs'][:15]),observed_reading_exact=sum(r['exact'] for r in old['outputs'][15:]),updates=events,production_changed=False,
        all_neural_parameters_trainable=True,other_module_rollout_allowed=False,
        next_action='Continue variant 3 process in curriculum order; review actual full replies and retained logic.')
    (R/'assessment.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
finally:
    state.update(status='diagnosis_only_training_stopped',training_pid=None,
        next_action='Review historical variant 3 factual-reply stage. Keep latest weights/RNG; next stages according to recorded process. Schedule remains paused.')
    (W/'CIAGLY_TRENING_TSI.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
