"""Clean joint rehearsal of rules, before factual association lessons."""
import copy,hashlib,json,random,time
from pathlib import Path
import torch
from evidence_generator import load_evidence_generator,batch_sources,answer_source
from flexible_logic_curriculum import build_logic,correct_logic_row,inverse_cases
from set_relation_curriculum import relation_lessons,build_relations,semantic_key
from mandatory_logic_runtime import MandatoryLogic
from mandatory_set_runtime import MandatorySets

W=Path(__file__).resolve().parent;R=W/'historical-foundation-training-20261026-v1'
R.mkdir(exist_ok=False)
torch.set_num_threads(2);torch.manual_seed(261018);rng=random.Random(261018)
source=W/'historical-foundation-20261026-v1/seed.pt'
source_report=json.loads(source.with_name('reconstruction.json').read_text(encoding='utf-8'))
assert hashlib.sha256(source.read_bytes()).hexdigest()==source_report['sha256']
cp=torch.load(source,map_location='cpu',weights_only=True)
model,tok=load_evidence_generator(source)
logic=MandatoryLogic();sets=MandatorySets(logic)
data=build_logic();set_train=relation_lessons();set_dev=build_relations()
assert not ({semantic_key(r) for r in set_train}&{semantic_key(r) for r in set_dev})

def write(name,value):(R/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
def emit(value):
    with (R/'progress.log').open('a',encoding='utf-8') as f:f.write(json.dumps(value,ensure_ascii=False)+'\n')
    print(json.dumps(value,ensure_ascii=False),flush=True)

# Cross-check the independent curriculum against the protected neural rules.
audited=0
for row in data['train']:
    if row['kind']!='gate':continue
    parts=row['id'].split('-');op,a,b=parts[-3:]
    expression=f'{op} {a}' if b=='None' else f'{a} {op} {b}'
    assert logic.solve(expression,mode=row.get('logic_mode','ternary'))['text']==row['answer'];audited+=1
for mode in ('ternary','binary'):
    for row in inverse_cases(mode):
        assert logic.missing(row['expression'],row['result'],mode=mode)['solutions']==row['solutions'];audited+=1
for row in set_train+set_dev+build_relations('held',261127):
    args=row['operands']
    assert sets.evaluate(row['relation'],args['A'],args['B'],args['C'],args['x'])['text']==row['answer'];audited+=1
write('data-audit.json',dict(checked=audited,correct=audited,labels_checked_against_protected_rules=True,
    logic_rule_sha256=logic.rule_sha256,set_rule_sha256=sets.rule_sha256,neural_operator_sha256=logic.checksum,
    dev_semantic_overlap=0,held_used_for_training=False))

def allowed(stage):
    ops=('BUF','NOT') if stage==0 else ('BUF','NOT','AND','OR') if stage==1 else ('BUF','NOT','AND','OR','NAND','NOR','XOR','XNOR','IMPLIES')
    relations=('membership',) if stage==0 else ('membership','subset','equality') if stage==1 else ('membership','subset','equality','union','intersection','difference')
    return ops,relations

def gate_rows(rows,ops):return [r for r in rows if r['kind']=='gate' and any('-gate-'+op+'-' in r['id'] for op in ops)]
def probes(stage):
    ops,relations=allowed(stage)
    return gate_rows(data['dev'],ops)+[r for r in set_dev if r['relation'] in relations]

@torch.inference_mode()
def evaluate(rows):
    model.eval();out=[]
    for row in rows:
        start=time.perf_counter()
        reply=answer_source(model,tok,row['context'],row['question'],max_tokens=8)
        out.append({**row,**reply,'correct':bool(correct_logic_row(row,reply['text'],reply['termination'])),
                    'milliseconds':round((time.perf_counter()-start)*1000,2)})
    summary=dict(correct=sum(r['correct'] for r in out),total=len(out),
        by_value={v:dict(correct=sum(r['correct'] for r in out if r['answer']==v),total=sum(r['answer']==v for r in out)) for v in 'TFU'},
        by_kind={k:dict(correct=sum(r['correct'] for r in out if r['kind']==k),total=sum(r['kind']==k for r in out)) for k in ('gate','set_relation')},
        mean_ms=sum(r['milliseconds'] for r in out)/len(out))
    return summary,out

def targets(rows):
    values=[tok.encode(r['answer']).ids+[tok.token_to_id('[EOS]')] for r in rows]
    result=torch.full((len(rows),max(map(len,values))),-100,dtype=torch.long)
    for i,value in enumerate(values):result[i,:len(value)]=torch.tensor(value)
    return result

opt=torch.optim.AdamW([
    dict(params=[p for n,p in model.named_parameters() if p.requires_grad and not n.startswith(('reader.','encoders.'))],lr=.001),
    dict(params=[p for p in model.reader.parameters() if p.requires_grad],lr=.0005),
    dict(params=[p for p in model.encoders.parameters() if p.requires_grad],lr=.00001)],weight_decay=.01)
stage=0;completed=0;best=-1;protected_ids=set();first_before=None
write('protocol.json',dict(source_checkpoint=str(source.relative_to(W)),source_sha256=source_report['sha256'],
    reconstructed_historical_components=True,later_components_initialized_fresh=True,
    optimizer_reset=True,association_lessons_enabled=False,all_active_neural_components_trainable=True,
    fixed_rules_trainable=False,balanced_TFU_each_update=True,unconstrained_reply_scored=True,
    no_rule_output_substitution_in_generator_evaluation=True,max_steps=120,max_seconds=1800,
    preexisting_reader_controls_not_carried_forward=True,production_changed=False))
summary,out=evaluate(probes(0));write('baseline.json',dict(**summary,outputs=out))
emit(dict(phase='clean_foundation_baseline',**summary))
start=time.monotonic()

def save_working():
    snapshot={**cp,'weights':model.state_dict(),'step':completed,'optimizer':opt.state_dict(),
              'foundation_stage':stage,'python_rng':rng.getstate(),'torch_rng':torch.get_rng_state()}
    torch.save(snapshot,R/'latest-training.tmp.pt');(R/'latest-training.tmp.pt').replace(R/'latest-training.pt')

for step in range(1,121):
    if (R/'STOP').exists() or (W/'STOP_CIAGLEGO_TRENINGU_TSI').exists():break
    ops,relations=allowed(stage)
    if step%2:
        op=rng.choice(ops)
        pool=gate_rows(data['train'],(op,))
    else:pool=[r for r in set_train if r['relation'] in relations]
    rows=[rng.choice([r for r in pool if r['answer']==v]) for v in 'TFU']
    rng.shuffle(rows)
    model.train();opt.zero_grad(set_to_none=True)
    memory,_=batch_sources(model,tok,rows)
    loss=model.teacher_force(memory,targets(rows),tok.token_to_id('[ASSISTANT]'),sequence_mean=True)
    loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.)
    def grad(prefix):return sum(float(p.grad.abs().sum()) for n,p in model.named_parameters() if n.startswith(prefix) and p.grad is not None)
    gradients={k:grad(k) for k in ('reader.','cell.','encoder_attention.','encoders.cores.0.','encoders.cores.1.','encoders.cores.0.retained.language.expansion_context.','encoders.cores.1.retained.language.expansion_context.')}
    opt.step();completed=step
    assert model.verify_logic() and logic.verify()
    if step==1:
        assert all(v>0 for v in gradients.values()),gradients
        write('integration-sensor.json',dict(step=step,gradient_sums=gradients,both_encoders_and_H512_reached=True,compiled_rules_unchanged=True))
    if step%5==0:emit(dict(phase='training',step=step,stage=stage,loss=float(loss.detach()),seconds=round(time.monotonic()-start,1)))
    timed=time.monotonic()-start>=1800
    if step%10==0 or timed:
        save_working()
        summary,out=evaluate(probes(stage))
        correct_ids={r['id'] for r in out if r['correct']}
        preserved=protected_ids<=correct_ids
        passed=summary['correct']==summary['total'] and preserved
        record=dict(step=step,stage=stage,**summary,passed=passed,qualified=passed,outputs=out,
                    prior_stage_answers_preserved=preserved,rule_weights_unchanged=logic.verify(),raw_generator_uses_rule_module=False)
        write('foundation-assessment.json',record)
        write('logic-sensor.json',{**record,'alarm':not passed,'scope':'Unconstrained generator agreement with protected rules'})
        write('progress.json',{k:v for k,v in record.items() if k!='outputs'})
        emit({k:v for k,v in record.items() if k!='outputs'})
        if preserved and summary['correct']>best:
            best=summary['correct'];torch.save({**cp,'weights':model.state_dict(),'step':step},R/'best-working.pt')
        if passed:
            protected_ids|=correct_ids
            torch.save({**cp,'weights':model.state_dict(),'step':step,'foundation_stage':stage},R/f'passed-stage-{stage}.pt')
            if stage<2:
                stage+=1;best=-1;emit(dict(phase='foundation_stage_advanced',step=step,stage=stage))
        time.sleep(3)
    if timed:break
save_working()
write('result.json',dict(completed_steps=completed,stage=stage,seconds=round(time.monotonic()-start,1),production_changed=False))
emit(dict(phase='completed',step=completed,stage=stage))
