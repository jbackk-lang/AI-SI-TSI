"""Grow all FFNs fourfold, preserve old function/Adam moments, then commit.

New incoming neurons are independent; outgoing new columns initially zero.
They can start learning immediately without replacing existing knowledge.
"""
import copy,json,time
from pathlib import Path
import torch
from context_span_reader_20261101 import load_student
from dialogue_generator_20261101 import pack,logits,generate
from tsi_rebuild_20261028.learning_head import head_run,advance
from tsi_rebuild_20261028.snapshots import SnapshotQueue,_json
from tsi_rebuild_20261028.optimizer_state import restore_optimizer
ROOT=Path(__file__).resolve().parent
RUN='capacity-expansion-20261103-1'

def region(shape):return tuple(slice(0,n) for n in shape)

def main():
    torch.set_num_threads(2)
    for lock in ('dictionary-semantics-training-20261102.lock','semantic-continuation-20261102.lock'):
        if (ROOT/lock).exists():raise RuntimeError('Training is still active')
    out=ROOT/'tsi_rebuild_20261028/runs'/RUN
    if out.exists():raise RuntimeError('Capacity run already exists; inspect rather than overwrite')
    parent_run=head_run();parent=SnapshotQueue(ROOT/'tsi_rebuild_20261028/runs'/parent_run/'snapshots').load()
    old=load_student(parent).eval()
    if parent['config'].get('ffn_capacity_multiplier',1)!=1:raise RuntimeError('Already expanded')
    with torch.random.fork_rng():
        torch.manual_seed(20261103)
        new=load_student(parent).eval()
        # Build expanded shapes before loading the original parameters.
        from context_span_reader_20261101 import ContextSpanTSI
        config={**parent['config'],'ffn_capacity_multiplier':4}
        width=parent['context_reader_weights']['context_reader.lexical.weight'].shape[1]
        new=ContextSpanTSI(lexical_matrix=True,lexical_width=width,
            dialogue_output='dialogue_output.weight' in parent['weights'],**config).eval()
    old_state=old.state_dict();state=new.state_dict();expanded={}
    for name,value in old_state.items():
        dest=state[name]
        if dest.shape==value.shape:state[name]=value.clone();continue
        if not any(name.endswith(s) for s in ('linear1.weight','linear1.bias','linear2.weight')):
            raise RuntimeError('Unexpected expansion: '+name)
        if name.endswith('linear2.weight'):dest.zero_()
        dest[region(value.shape)]=value
        expanded[name]=dict(before=list(value.shape),after=list(dest.shape))
    new.load_state_dict(state,strict=True)
    optimizer=copy.deepcopy(parent['optimizer']);moments_preserved=True
    for group in optimizer['param_groups']:
        for name,identifier in zip(group['parameter_names'],group['params']):
            if name not in expanded or identifier not in optimizer['state']:continue
            saved=optimizer['state'][identifier]
            for key in ('exp_avg','exp_avg_sq','max_exp_avg_sq'):
                if key not in saved:continue
                previous=saved[key];current=torch.zeros_like(state[name]);current[region(previous.shape)]=previous
                moments_preserved &= torch.equal(current[region(previous.shape)],previous)
                saved[key]=current
    restore_optimizer(new,optimizer)
    assessment=json.loads((ROOT/'tsi_rebuild_20261028/runs'/parent_run/'assessment.json').read_text(encoding='utf-8'))
    rows=[r for g in ('after','after_known_intents','after_unseen') for r in assessment[g]['outputs']]
    source,prefix,_=pack(rows,'cpu')
    with torch.no_grad():difference=float((logits(old,source,prefix)-logits(new,source,prefix)).abs().max())
    before=generate(old,[r['source'] for r in rows],max_tokens=112)
    after=generate(new,[r['source'] for r in rows],max_tokens=112)
    parity=all(a['text']==b['text'] and a['termination']==b['termination'] for a,b in zip(before,after))
    preserved=all(torch.equal(state[n][region(v.shape)],v) for n,v in old_state.items())
    checks=dict(original_parameters_preserved=preserved,optimizer_moments_preserved=moments_preserved,
        initial_answers_identical=parity,finite_parameters=all(bool(torch.isfinite(p).all()) for p in new.parameters()))
    report=dict(parent_run=parent_run,run=RUN,step=parent['step'],parameters_before=sum(p.numel() for p in old.parameters()),
        parameters_after=sum(p.numel() for p in new.parameters()),ffn_multiplier=4,expanded_parameters=expanded,
        initial_log_probability_max_difference=difference,checks=checks,
        pairs=[dict(source=r['source'],before=a['text'],after=b['text']) for r,a,b in zip(rows,before,after)],
        runtime_changed=False)
    _json(ROOT/'CAPACITY_EXPANSION_20261103.json',report)
    if not all(checks.values()) or difference>1e-4:raise RuntimeError('Expansion parity failed; learning head unchanged')
    payload={**parent,'config':new.config,'optimizer':optimizer,
        'weights':{k:v for k,v in state.items() if not k.startswith('context_reader.')},
        'context_reader_weights':{k:v for k,v in state.items() if k.startswith('context_reader.')},
        'capacity_expansion':{k:v for k,v in report.items() if k not in ('pairs','expanded_parameters')}}
    out.mkdir();SnapshotQueue(out/'snapshots').save(payload,parent['step']);advance(RUN,parent_run)
    print(json.dumps({k:v for k,v in report.items() if k not in ('pairs','expanded_parameters')},ensure_ascii=False),flush=True)
if __name__=='__main__':main()
