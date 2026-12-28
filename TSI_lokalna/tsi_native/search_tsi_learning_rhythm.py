"""Equal-budget rhythm search on isolated copies; never deploys a winner.

Small-sample screening followed by a second seed and separate held evaluation.
All final answers are generated with excitation OFF. No generated text trains
the model. The ongoing integrated training is not paused or modified.
"""
import argparse,copy,ctypes,hashlib,json,math,random,re,time
from pathlib import Path
import torch
from torch.nn import functional as F
from evidence_generator import load_evidence_generator,batch_sources,answer_source
from neural_span_reader import read_source
from flexible_logic_curriculum import build_logic,correct_logic_row
from span_reader_curriculum import build
from learning_rhythm_schedule import schedule

W=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument('--run',default='rhythm-search-20261026-v1')
parser.add_argument('--steps',type=int,default=32)
parser.add_argument('--seconds',type=int,default=7200)
parser.add_argument('--timing',action='store_true')
parser.add_argument('--reuse-parent-dir',type=Path)
parser.add_argument('--period',type=int,default=8)
parser.add_argument('--fade-steps',type=int)
parser.add_argument('--cooldown-steps',type=int)
args=parser.parse_args();assert re.fullmatch('[a-z0-9-]+',args.run)
if args.fade_steps is None:args.fade_steps=min(8,args.steps) if args.timing else 0
if args.cooldown_steps is None:args.cooldown_steps=8 if args.timing else 0
assert 0<=args.fade_steps<=args.steps and args.cooldown_steps>=0
R=W/args.run;R.mkdir(exist_ok=False)
torch.set_num_threads(1)
if hasattr(ctypes,'windll'):
    ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(),0x4000)
controller=json.loads((W/'CIAGLY_TRENING_TSI.json').read_text(encoding='utf-8'))
source_dir=W/controller['previous_run']
if args.reuse_parent_dir:
    parent_dir=args.reuse_parent_dir.resolve();assert parent_dir.parent==W
    prior_protocol=json.loads((parent_dir/'protocol.json').read_text(encoding='utf-8'))
    source_dir=W/prior_protocol['parent_from_completed_round']
assert source_dir.parent==W and (source_dir/'result.json').exists()
source=parent_dir/'parent.pt' if args.reuse_parent_dir else source_dir/'latest-training.pt';seed_bytes=source.read_bytes()
if args.reuse_parent_dir:assert hashlib.sha256(seed_bytes).hexdigest()==prior_protocol['parent_sha256']
(R/'parent.pt').write_bytes(seed_bytes);parent_sha=hashlib.sha256(seed_bytes).hexdigest();del seed_bytes
parent=R/'parent.pt';cp=torch.load(parent,map_location='cpu',weights_only=True)
logic=build_logic();roles=build()
held_validation=logic['held']
if args.timing:
    # A new final set: the shape search may already have inspected its own held
    # cases. Timing confirmation therefore gets different composed formulas.
    import itertools
    from flexible_logic_curriculum import row as logic_row,LEGEND,format_values
    from logical_rehearsal_cases import gate
    held_validation=[]
    for a,b,c in itertools.product('TFU',repeat=3):
        formulas=[(f'({a} OR {b}) IMPLIES NOT {c}',gate('IMPLIES',gate('OR',a,b),gate('NOT',c))),
                  (f'NOT {a} AND ({b} XOR {c})',gate('AND',gate('NOT',a),gate('XOR',b,c)))]
        for index,(expression,value) in enumerate(formulas):
            held_validation.append(logic_row(f'timing-held-{a}{b}{c}-{index}',LEGEND,
                f'Oblicz wyrażenie {expression}. Podaj T, F lub U.',value,'composition'))
    for known,result in itertools.product('TFU',repeat=2):
        for index in (0,1):
            expression=f'(X OR {known}) AND X' if index==0 else f'X IMPLIES (NOT X OR {known})'
            values=[v for v in 'TFU' if (gate('AND',gate('OR',v,known),v) if index==0 else gate('IMPLIES',v,gate('OR',gate('NOT',v),known)))==result]
            held_validation.append(logic_row(f'timing-held-inverse-{known}{result}-{index}',LEGEND,
                f'Znajdź wszystkie X spełniające {expression} = {result}. Podaj zbiór.',format_values(values),'inverse',solutions=values))
    assert len(held_validation)==72
old=json.loads((W/'direct-cross-decoder-20261023-v1/report.json').read_text(encoding='utf-8'))['outputs']['guard']
old += [dict(prompt=r['prompt'],answer=r['target']) for r in json.loads((W/'language-value-focus-20261026-v1/teaching-after.json').read_text(encoding='utf-8'))]
old=list({(r['prompt'],r['answer']):r for r in old}.values())
source_cases=json.loads((source_dir/'latest-answers.json').read_text(encoding='utf-8'))
sampler=random.Random(261083)
validation=[]
for expected in 'TFU':
    validation+=sampler.sample([r for r in logic['dev'] if r['kind']=='gate' and r['answer']==expected],4)
    validation+=sampler.sample([r for r in logic['dev'] if r['kind'].startswith('opening') and r['answer']==expected],2)
for category in ('none','unique','many'):
    candidates=[r for r in logic['dev'] if r['kind']=='inverse' and (len(r['solutions'])==0 if category=='none' else len(r['solutions'])==1 if category=='unique' else len(r['solutions'])>1)]
    validation+=sampler.sample(candidates,2)
assert len(validation)==24
start=time.monotonic()
def write(name,value):(R/name).write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
def emit(value):
    print(json.dumps(value,ensure_ascii=False),flush=True)
    with (R/'progress.log').open('a',encoding='utf-8') as f:f.write(json.dumps(value,ensure_ascii=False)+'\n')
def stopped():return (R/'STOP').exists() or (W/'STOP_CIAGLEGO_TRENINGU_TSI').exists() or time.monotonic()-start>=args.seconds
def norm(text):return ' '.join(re.findall(r'\w+',text.casefold()))
def sequence_loss(model,tok,rows):
    memory,_=batch_sources(model,tok,rows)
    texts=[r['answer'] if not r['missing'] else 'Nie ma tej informacji w tekście.' for r in rows]
    targets=[tok.encode(t).ids+[tok.token_to_id('[EOS]')] for t in texts]
    gold=torch.full((len(rows),max(map(len,targets))),-100,dtype=torch.long)
    for i,t in enumerate(targets):gold[i,:len(t)]=torch.tensor(t)
    return model.teacher_force(memory,gold,tok.token_to_id('[ASSISTANT]'))
@torch.inference_mode()
def assess(model,tok,rows):
    model.eval();model.encoder_excitation=0.0;outputs=[]
    for row in rows:
        result=answer_source(model,tok,row['context'],row['question'],max_tokens=32)
        outputs.append({**row,**result,'correct':bool(correct_logic_row(row,result['text'],result['termination']))})
    return dict(correct=sum(r['correct'] for r in outputs),total=len(outputs),gate_correct=sum(r['correct'] for r in outputs if r['kind']=='gate'),outputs=outputs)
@torch.inference_mode()
def guard(model,tok):
    model.eval();model.encoder_excitation=0.0;read_correct=set();source_correct=set();language_correct=set()
    for row in roles['dev']:
        reply=read_source(model.reader,tok,row['context'],row['question'])
        if (reply['status']=='unknown' if row['missing'] else reply['status']=='answered' and norm(reply['answer'])==norm(row['answer'])):read_correct.add(row['id'])
    for row in source_cases:
        reply=answer_source(model,tok,row['context'],row['question'],max_tokens=64)
        if norm(reply['text'])==norm(row['expected']) and reply['termination']=='model_eos':source_correct.add(row['id'])
    for i,row in enumerate(old):
        p=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(row['prompt']).ids+[tok.token_to_id('[ASSISTANT]')]
        g=tok.encode(row['answer']).ids+[tok.token_to_id('[EOS]')]
        predicted=model.reader.backbone(torch.tensor([p+g[:-1]]))[0,len(p)-1:].argmax(-1)
        if torch.equal(predicted,torch.tensor(g)):language_correct.add(i)
    model.verify_logic()
    return dict(read=sorted(read_correct),source=sorted(source_correct),language=sorted(language_correct))

names=('constant','sine4','sine8','sine16','reverse8','superposition16and4','pattern232332')
if args.timing:names=('constant','abrupt0','aligned0','alignedquarter','alignedhalf','alignedthreequarters','lesson_only','review_only','opposed','interleaved_events')
def wave(name):
    return schedule(name,steps=args.steps,period=args.period,timing=args.timing,fade_steps=0 if name=='abrupt0' else args.fade_steps)
write('protocol.json',dict(parent_sha256=parent_sha,parent_from_completed_round=source_dir.name,all_original_encoders_H512_reader_decoder_trainable=True,
    schemes=names,steps_per_scheme=args.steps,nonzero_excitation_RMS=0.002,all_schemes_same_data_order_optimizer_and_dropout_seed=True,
    validation_rows=24,held_rows=len(held_validation),max_seconds=args.seconds,
    evaluation_with_excitation_off=True,old_reply_guards_required=True,automatic_deployment=False,
    physical_resonance_assumed=False,main_training_unchanged=True,timing_comparison=args.timing,
    timing_units='optimizer updates and separate lesson/rehearsal forwards',period_updates=args.period,
    stage_order=['new_logic_lesson','source_role_rehearsal','raw_language_rehearsal_unexcited','backward','optimizer_step'],
    equal_RMS_over_lesson_and_rehearsal_events=True,stage_only_schemes_have_higher_peak_for_same_RMS=True,
    fade_steps=args.fade_steps,cooldown_steps=args.cooldown_steps,cooldown_learning_rate_factor=0.25,
    all_arms_receive_identical_cooldown_budget=True,abrupt0_is_no_fade_comparator=True,
    schedules={name:wave(name) for name in names},
    excitation_statistics={name:dict(mean=sum(v for pair in wave(name) for v in pair)/(2*args.steps),peak=max(abs(v) for pair in wave(name) for v in pair)) for name in names}))
model,tok=load_evidence_generator(parent)
baseline=assess(model,tok,validation);reference=guard(model,tok)
write('baseline.json',dict(validation=baseline,guard=reference));emit(dict(phase='baseline',validation_correct=baseline['correct'],protected={k:len(v) for k,v in reference.items()}))
del model

def run_scheme(name,seed,held=False):
    model,tok=load_evidence_generator(parent);torch.manual_seed(seed);rng=random.Random(seed)
    groups=[dict(params=[p for n,p in model.named_parameters() if not n.startswith(('reader.','encoders.'))],lr=0.001),dict(params=model.reader.parameters(),lr=1e-6),dict(params=[p for p in model.encoders.parameters() if p.requires_grad],lr=1e-7)]
    opt=torch.optim.AdamW(groups,weight_decay=0.01);opt.load_state_dict(copy.deepcopy(cp['optimizer']))
    offsets=wave(name);completed=0
    plan=[(rng.choice(logic['train']),rng.choice(roles['train']),rng.choice(old)) for _ in range(args.steps)]
    for i,(lesson,replay,old_reply) in enumerate(plan):
        if stopped():break
        model.train();opt.zero_grad(set_to_none=True);model.encoder_excitation=offsets[i][0]
        loss=sequence_loss(model,tok,[lesson])
        model.encoder_excitation=offsets[i][1]
        loss=loss+0.7*sequence_loss(model,tok,[replay])
        model.encoder_excitation=0.0
        p=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(old_reply['prompt']).ids+[tok.token_to_id('[ASSISTANT]')]
        g=tok.encode(old_reply['answer']).ids+[tok.token_to_id('[EOS]')]
        loss+=0.5*F.cross_entropy(model.reader.backbone(torch.tensor([p+g[:-1]]))[0,len(p)-1:],torch.tensor(g))
        loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.0);opt.step();model.verify_logic();completed=i+1
        emit(dict(phase='training_copy',scheme=name,seed=seed,step=completed,lesson_excitation=offsets[i][0],review_excitation=offsets[i][1],loss=float(loss.detach())))
    model.encoder_excitation=0.0
    if completed<args.steps:
        emit(dict(phase='incomplete_scheme',scheme=name,completed=completed));return None
    before_cooldown=None
    if args.cooldown_steps:
        before_cooldown=assess(model,tok,validation)
        write(f'{name}-{seed}-immediately-off.json',before_cooldown)
        rates=[group['lr'] for group in opt.param_groups]
        for group in opt.param_groups:group['lr']*=0.25
        # Only previously presented training examples; no held/dev feedback.
        cooldown_plan=random.Random(seed+1000).choices(plan,k=args.cooldown_steps)
        cooldown_completed=0
        for i,(lesson,replay,old_reply) in enumerate(cooldown_plan):
            if stopped():break
            model.train();model.encoder_excitation=0.0;opt.zero_grad(set_to_none=True)
            loss=sequence_loss(model,tok,[lesson])+0.7*sequence_loss(model,tok,[replay])
            p=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(old_reply['prompt']).ids+[tok.token_to_id('[ASSISTANT]')]
            g=tok.encode(old_reply['answer']).ids+[tok.token_to_id('[EOS]')]
            loss=loss+0.5*F.cross_entropy(model.reader.backbone(torch.tensor([p+g[:-1]]))[0,len(p)-1:],torch.tensor(g))
            loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),1.0);opt.step();model.verify_logic();cooldown_completed=i+1
            emit(dict(phase='unexcited_consolidation',scheme=name,seed=seed,step=cooldown_completed,loss=float(loss.detach())))
        for group,rate in zip(opt.param_groups,rates):group['lr']=rate
        if cooldown_completed<args.cooldown_steps:return None
    score=assess(model,tok,validation);retained=guard(model,tok)
    preserved=all(set(reference[k])<=set(retained[k]) for k in reference)
    report=dict(scheme=name,seed=seed,steps=completed,correct=score['correct'],total=24,gate_correct=score['gate_correct'],old_replies_preserved=preserved,retained={k:len(v) for k,v in retained.items()},excitation_off=True)
    if before_cooldown:report.update(immediately_off_correct=before_cooldown['correct'],after_consolidation_correct=score['correct'],cooldown_updates=args.cooldown_steps)
    write(f'{name}-{seed}-answers.json',score)
    if held:
        hs=assess(model,tok,held_validation);report['held_correct']=hs['correct'];report['held_total']=hs['total'];write(f'{name}-{seed}-held.json',hs)
    write(f'{name}-{seed}-result.json',report);emit(dict(phase='scheme_completed',**report))
    return report

screen=[]
for name in names:
    if stopped():break
    result=run_scheme(name,261085)
    if result:screen.append(result)
    write('screening.json',screen)
confirmation=[];control=next((r for r in screen if r['scheme']=='constant'),None)
if len(screen)==len(names) and control:
    candidates=sorted([r for r in screen if r['scheme']!='constant' and r['old_replies_preserved'] and r['correct']>control['correct']],key=lambda r:(r['correct'],r['gate_correct']),reverse=True)[:2]
    if candidates:
        for name in ['constant']+[r['scheme'] for r in candidates]:
            if stopped():break
            result=run_scheme(name,261086,held=True)
            if result:confirmation.append(result)
            write('confirmation.json',confirmation)
confirmed_control=next((r for r in confirmation if r['scheme']=='constant'),None)
winners=[]
if confirmed_control:
    winners=[r for r in confirmation if r['scheme']!='constant' and r['old_replies_preserved'] and r['correct']>confirmed_control['correct'] and r['held_correct']>confirmed_control['held_correct']]
write('result.json',dict(status='complete' if len(screen)==len(names) else 'partial',screening=screen,confirmation=confirmation,
    best_confirmed_scheme=max(winners,key=lambda r:r['held_correct'])['scheme'] if winners else None,
    stable_benefit_found=bool(winners),physical_resonance_established=False,main_training_changed=False,
    weights_deployed=False,seconds=round(time.monotonic()-start,1)))
emit(dict(phase='finished',confirmed_schemes=[r['scheme'] for r in winners],main_training_changed=False))
