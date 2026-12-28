"""Balanced native state learning; protect every previously correct answer."""
from pathlib import Path
import sys, json, copy, time, hashlib, collections
import torch
from torch.nn import functional as F
from tokenizers import Tokenizer
W = Path(__file__).resolve().parent
sys.path.append((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from joint_core import restore_joint
from cross_attention_decoder import CrossAttentionDecoder
from direct_decoder_runtime import DirectDecoderRuntime
from logic_weight_guard import LogicWeightGuard
from source_role_groups import source_role_groups
from logical_rehearsal_cases import grade, STATES
from frozen_gate_reference import reference_input
from state_loss import state_loss
from reference_attention_target import reference_positions
from temporal_paraphrase_curriculum import build as build_time
from time_hint_curriculum import build as build_old_time

R = W / 'native-capacity-rehearsal-20261023-v1'
R.mkdir(exist_ok=True)
if (R/'protocol.json').exists(): raise RuntimeError('Existing experiment preserved')
torch.set_num_threads(1); torch.manual_seed(231024)
start = time.monotonic()
def write(name, value):
    (R/name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
def progress(phase, **kw):
    v = dict(phase=phase, seconds=round(time.monotonic()-start,1), **kw)
    write('status.json', v); print(json.dumps(v, ensure_ascii=False), flush=True)
registry = json.loads((W/'MODEL_FOR_NEXT_TESTS.json').read_text(encoding='utf-8'))
assert registry['accepted']['sha256']=='abf9fdcfca34e146372a1afc567bf08e3628e8a94e173e462db2689ef07400c7'
parent=W/'native-capacity-20261023-v1/seed.pt'
expansion=json.loads((W/'native-capacity-20261023-v1/expansion-report.json').read_text(encoding='utf-8'))
seed_sha=expansion['checkpoint_sha256']
assert hashlib.sha256(parent.read_bytes()).hexdigest()==seed_sha
assert expansion['protected_correct']==98
cp = torch.load(parent, weights_only=True, map_location='cpu')
source = restore_joint(cp['encoder_checkpoint']).eval(); source.coupling_enabled=False
for p in source.parameters(): p.requires_grad_(False)
guard = LogicWeightGuard(source)
decoder = CrossAttentionDecoder(context_width=cp['cross_attention_context_width'], **cp['generator_config'])
decoder.load_state_dict(cp['generator_weights']); decoder.eval()
tok = Tokenizer.from_str(cp['tokenizer_json']); st = source._tokenizer
runtime = DirectDecoderRuntime(source, decoder, tok)
prior = W/'balanced-time-consolidation-20261023-v1'
logic = json.loads((prior/'after-logic.json').read_text(encoding='utf-8'))
facts = json.loads((prior/'guard-snapshot-6.json').read_text(encoding='utf-8'))
time_test = json.loads((prior/'after-time-transfer.json').read_text(encoding='utf-8'))
protected = [{**r,'answer':r['generated']} for r in facts]
protected += [r for r in logic+time_test if r['correct']]
assert len(protected)==98 and len({r['prompt'] for r in protected})==98
assert sum(r['correct'] for r in logic)==47
by_state = {s:[r for r in logic if r['answer']==s] for s in STATES}
generic = []
for sid in (1,2):
    for s in STATES:
        generic.append(dict(prompt='Przeczytaj wynik reguły w podanym źródle. Odpowiedz jednym symbolem: T, F albo U.',
            answer=s, kind='gate', gate='BUF', operands=[s,None], reference=dict(gate='BUF',operands=[s,None],source_id=sid)))
bos,user,assistant,eos = [tok.token_to_id(s) for s in ('[BOS]','[USER]','[ASSISTANT]','[EOS]')]
def tensors(r):
    prefix=[bos,user]+tok.encode(r['prompt']).ids+[assistant]
    target=tok.encode(r['answer']).ids+[eos]
    assert len(prefix)+len(target)<decoder.config['context']
    return torch.tensor([prefix+target[:-1]]),torch.tensor([[-100]*(len(prefix)-1)+target]),len(prefix)-1
memory_cache={}
def memory(r):
    text,_=reference_input(r['prompt'],r.get('reference'))
    if text in memory_cache:return memory_cache[text]
    enc=st.encode(text)
    ids=[st.token_to_id('[BOS]'),st.token_to_id('[USER]')]+enc.ids+[st.token_to_id('[ASSISTANT]')]
    assert len(ids)<source.config['context']
    x=torch.tensor([ids]); n=torch.tensor([len(ids)]); g=torch.tensor([source_role_groups(text,enc)])
    a=source.cores[0].represent(x,n,g)[1]; b=source.cores[1].represent(x,n,g)[1]
    mask=torch.zeros(1,len(ids),dtype=torch.bool); mask[:,:2]=True; mask[:,-1]=True
    result=torch.cat([a,b],1).detach(),torch.cat([mask,mask],1)
    memory_cache[text]=result
    return result
teacher={}
with torch.no_grad():
    for i,r in enumerate(protected):
        x,y,_=tensors(r); m,pad=memory(r)
        teacher[r['prompt']]=decoder(x,m,pad)[y.ne(-100)].softmax(-1).clone()
progress('teacher_cached', protected=len(protected))

# This changes existing neural weights only; inference remains unmodified.
# Output and input embeddings are tied. Update the three state rows with SGD,
# leaving every other vocabulary row intact during this focused experiment.
state_ids=[tok.encode(s).ids for s in STATES]
assert all(len(ids)==1 for ids in state_ids) and len({ids[0] for ids in state_ids})==3
row_mask=torch.zeros_like(decoder.embedding.weight); row_mask[[ids[0] for ids in state_ids]]=1
# Existing output vocabulary stays frozen during rehearsal.
def added_parameter(n):
    return n.startswith(('blocks.','cross_attention.','cross_norm.')) and int(n.split('.')[1])>=4
for n,p in decoder.named_parameters():p.requires_grad_(added_parameter(n) or n=='cross_gate')
gate_mask=torch.zeros_like(decoder.cross_gate);gate_mask[4:]=1
decoder.cross_gate.register_hook(lambda g:g*gate_mask)
frozen_decoder={n:p.detach().clone() for n,p in decoder.named_parameters() if not added_parameter(n)}
initial_added={n:p.detach().clone() for n,p in decoder.named_parameters() if added_parameter(n)}
groups=[dict(params=[p for n,p in decoder.named_parameters() if added_parameter(n)],lr=3e-4),
        dict(params=[decoder.cross_gate],lr=3e-3)]
opt=torch.optim.AdamW(groups,weight_decay=0.)
params=[p for g in groups for p in g['params']]
assert len(params)==len({id(p) for p in params})
initial_embedding=decoder.embedding.weight.detach().clone()
time_curriculum=build_old_time()
fresh_time_test=build_time()['test']
time_order=list(range(10))
schedule=[]
for step in range(10):
    sampled=[by_state[s][(3*step+i)%len(by_state[s])] for s in STATES for i in range(3)]
    sampled += time_curriculum['batches'][time_order[step]]
    replay=[protected[(10*step+i)%len(protected)] for i in range(10)]
    schedule.append((sampled,replay))
coverage=collections.Counter(r['prompt'] for _,rs in schedule for r in rs)
assert set(coverage)=={r['prompt'] for r in protected}
exposure=collections.Counter(r['answer'] for a,b in schedule for r in a+b if r['kind']=='gate')
class_weights={s:max(exposure.values())/exposure[s] for s in STATES}
assert {r['prompt'] for a,b in schedule for r in a if r['kind']=='gate'}=={r['prompt'] for r in logic}
write('protocol.json',dict(parent_sha256=seed_sha,steps=10,
    rehearsal_only=True,original_decoder_and_encoders_frozen=True,all_69_gates_rehearsed=True,all_40_hour_examples_rehearsed=True,
    model_parameters=expansion['new_parameters'],decoder_layers=12,added_layers_learning_rate=3e-4,
    rehearsed_time_count=40,new_time_teaching_count=0,fresh_time_test_total=16,
    old_parameters_frozen=True,
    actual_gate_exposure=dict(exposure), supervised_class_weights=class_weights, attention_result_span_coefficient=.3,
    protected=98, replay_coverage_min=min(coverage.values()), snapshots=[5,10],
    canonical_states=list(STATES), state_token_ids=state_ids,
    full_vocabulary_decoding=True, reference_in_encoder_only=True,
    all_other_embedding_rows_frozen=True, rules=guard.manifest(), deployed=False))
write('dataset.json',dict(generic=generic,formal=logic,protected=protected,
    new_time_training=[r for a,b in schedule for r in a if r['kind']=='fact'],fresh_time_test=fresh_time_test,
    schedule=[dict(teaching=[r['prompt'] for r in a],replay=[r['prompt'] for r in b]) for a,b in schedule]))

def loss(r,replay):
    x,y,pos=tensors(r); m,pad=memory(r); logits=decoder(x,m,pad)
    value=F.cross_entropy(logits.flatten(0,1),y.flatten(),ignore_index=-100)
    if r['kind']=='gate':
        value=(value+state_loss(logits[0,pos],tok,r['answer']))*class_weights[r['answer']]
        text,_=reference_input(r['prompt'],r['reference']); enc=st.encode(text)
        indices=reference_positions(text,enc,m.shape[1]//2,r['answer'])
        mass=decoder.cross_attention_weights[-1][0,pos,indices].sum()
        value=value-.3*mass.clamp_min(1e-8).log()
    if replay: value=value+2*F.kl_div(logits[y.ne(-100)].log_softmax(-1),teacher[r['prompt']],reduction='batchmean')
    return value
history=[]
for step,(sampled,replay) in enumerate(schedule,1):
    if (R/'STOP').exists(): raise KeyboardInterrupt('Accepted model preserved')
    decoder.capture_cross_attention=True
    opt.zero_grad(set_to_none=True)
    total=0.; batch=[(r,False) for r in sampled]+[(r,True) for r in replay]
    for r,is_replay in batch:
        value=loss(r,is_replay)/len(batch); total+=float(value.detach()); value.backward()
    if step==1:
        assert all(p.grad is None for p in source.parameters())
        new_norm=float(sum(p.grad.square().sum() for n,p in decoder.named_parameters() if added_parameter(n) and p.grad is not None).sqrt())
        assert new_norm>0
        write('gradient-check.json',dict(original_encoders_frozen=True,new_decoder_gradient_norm=new_norm))
    torch.nn.utils.clip_grad_norm_(params,1.,error_if_nonfinite=True)
    opt.step(); guard.verify()
    for n,initial in frozen_decoder.items():
        actual=decoder.get_parameter(n).detach()
        assert torch.equal(actual[:4],initial[:4]) if n=='cross_gate' else torch.equal(actual,initial),n
    assert torch.equal(decoder.embedding.weight.detach()[row_mask[:,0]==0],initial_embedding[row_mask[:,0]==0])
    history.append(dict(step=step,loss=total)); progress('training',step=step,loss=total)
    if step in (5,10):
        out={k:v for k,v in cp.items() if k not in ('optimizer','torch_rng','sample_rng')}
        out.update(generator_weights=copy.deepcopy(decoder.state_dict()),
            encoder_checkpoint={**cp['encoder_checkpoint'],'weights':copy.deepcopy(source.state_dict())},
            rehearsal_step=step,parent_checkpoint_sha256=seed_sha,frozen_logic_policy=guard.manifest())
        torch.save(out,R/f'snapshot-{step}.pt')
write('training-history.json',history)
def evaluate(rows,name):
    out=[]
    for i,r in enumerate(rows,1):
        limit=160 if r.get('kind')=='language' else (8 if r['kind']=='gate' else 48)
        with torch.no_grad():
            x,y,pos=tensors(r);m,pad=memory(r);expected=y[0,pos:].tolist()
            predicted=decoder(x,m,pad)[0,pos:].argmax(-1).tolist()
        if predicted==expected:
            a=dict(text=tok.decode(predicted[:-1]),ended_with_eos=True,causally_verified_greedy_path=True)
        else:
            a=runtime.answer(r['prompt'],max_new_tokens=limit,gate_reference=r.get('reference'))
        out.append({**r,'generated':a['text'],'ended_with_eos':a['ended_with_eos'],'correct':bool(grade(r,a['text'],a['ended_with_eos']))})
        write(name+'.partial.json',out)
        if i%16==0: progress(name,done=i,total=len(rows))
    write(name+'.json',out); return out
checks=[]
decoder.capture_cross_attention=False
for step in (10,5):
    tested=torch.load(R/f'snapshot-{step}.pt',weights_only=True,map_location='cpu')
    source.load_state_dict(tested['encoder_checkpoint']['weights']);decoder.load_state_dict(tested['generator_weights']);guard.verify()
    kept=evaluate(protected,f'protected-{step}')
    full=evaluate(logic,f'logic-{step}')
    probe=evaluate(generic,f'generic-{step}')
    times=evaluate(time_test,f'time-{step}')
    fresh=evaluate(fresh_time_test,f'fresh-time-{step}')
    check=dict(step=step,protected_correct=sum(r['correct'] for r in kept),protected_total=98,
        logic_correct=sum(r['correct'] for r in full),logic_total=69,
        by_state={s:dict(correct=sum(r['correct'] for r in full if r['answer']==s),total=len(by_state[s])) for s in STATES},
        generic_correct=sum(r['correct'] for r in probe),time_correct=sum(r['correct'] for r in times),
        fresh_time_correct=sum(r['correct'] for r in fresh),fresh_time_total=16,
        accepted=all(r['correct'] for r in kept) and (sum(r['correct'] for r in full)>47 or any(r['correct'] for r in fresh)))
    checks.append(check);progress('assessment',**check)
    if check['accepted']:break
added_change=float(sum((p.detach()-initial_added[n]).square().sum() for n,p in decoder.named_parameters() if n in initial_added).sqrt())
write('report.json',dict(checks=checks,registry_changed=False,deployed=False,
    added_parameter_change_l2=added_change,parent_sha256=seed_sha,model_parameters=expansion['new_parameters'],
    rehearsed_time_count=40,new_time_teaching_count=0,
    note='Rehearsal of previously used hour and gate exercises. Original encoders and decoder weights remain unchanged; added layers learn before joint tuning. Class exposure includes replay. Fresh wording held out.'))
progress('completed',checks=checks)
