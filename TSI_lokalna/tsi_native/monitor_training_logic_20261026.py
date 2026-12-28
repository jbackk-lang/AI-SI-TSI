"""Read-only logic probes of actual TSI checkpoints during a bounded training run.

Reference values only grade replies. No solver or table replaces model output,
and none of the generated text is fed back into training.
"""
import argparse,hashlib,io,json,math,time
from pathlib import Path
import torch
from evidence_generator import load_evidence_generator,answer_source
from logical_rehearsal_cases import grade

W=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument('--run',default='evidence-generator-20261026-v2')
parser.add_argument('--seconds',type=int,default=3600)
args=parser.parse_args()
R=(W/args.run).resolve()
assert R.parent==W
O=R/'logic-monitor';O.mkdir(exist_ok=True)
torch.set_num_threads(1)
formal=[r for r in json.loads((W/'mixed-logical-rehearsal-20261023-v1/dataset.json').read_text(encoding='utf-8'))['all_cases'] if r['kind'] in ('gate','sentence')]
assert len(formal)==87
semantic=[
 ('Ewa ma zielony plecak. Adam ma czerwony plecak.','Jakiego koloru jest plecak Ewy?','zielony','owner'),
 ('Ewa ma czerwony plecak. Adam ma zielony plecak.','Jakiego koloru jest plecak Ewy?','czerwony','owner'),
 ('Zielony plecak ma Ewa. Czerwony plecak ma Adam.','Jakiego koloru jest plecak Ewy?','Zielony','order'),
 ('Czerwony plecak ma Ewa. Zielony plecak ma Adam.','Jakiego koloru jest plecak Ewy?','Czerwony','order'),
 ('Ewa ma plecak. Adam ma czerwony plecak.','Jakiego koloru jest plecak Ewy?','Nie ma tej informacji w tekście.','absence'),
 ('Ewa nie ma czerwonego plecaka. Ewa ma zielony plecak.','Jakiego koloru jest plecak Ewy?','zielony','negation'),
 ('Ewa nie ma zielonego plecaka. Ewa ma czerwony plecak.','Jakiego koloru jest plecak Ewy?','czerwony','negation'),
 ('Spotkanie Ewy było o 14:30. Nowa godzina spotkania Ewy to 16:45.','Jaka jest nowa godzina spotkania Ewy?','16:45','current_time'),
 ('Spotkanie Ewy było o 16:45. Nowa godzina spotkania Ewy to 14:30.','Jaka jest nowa godzina spotkania Ewy?','14:30','current_time'),
 ('Spotkanie Ewy jest o 14:30. Spotkanie Adama jest o 09:15.','O której jest spotkanie Ewy?','14:30','owner_time'),
 ('Spotkanie Ewy jest o 09:15. Spotkanie Adama jest o 14:30.','O której jest spotkanie Ewy?','09:15','owner_time'),
 ('Ewa jedzie jutro do Gdańska. Adam jedzie pojutrze do Krakowa.','Dokąd jedzie Ewa?','Gdańska','destination'),
]
def normalized(text):return ' '.join(text.casefold().rstrip('.!?').split())
@torch.inference_mode()
def raw_reply(model,tok,prompt):
    ids=[tok.token_to_id('[BOS]'),tok.token_to_id('[USER]')]+tok.encode(prompt).ids+[tok.token_to_id('[ASSISTANT]')]
    generated=[]
    if len(ids)>=model.config['context']:return dict(text='',termination='context_overflow')
    for _ in range(min(12,model.config['context']-len(ids))):
        token=int(model(torch.tensor([ids+generated]))[0,-1].argmax())
        if token==tok.token_to_id('[EOS]'):return dict(text=tok.decode(generated),termination='model_eos')
        generated.append(token)
    return dict(text=tok.decode(generated),termination='token_budget')
def inspect(path,label):
    model,tok=load_evidence_generator(path)
    outputs=[]
    for i,row in enumerate(formal):
        reply=raw_reply(model.reader.backbone,tok,row['prompt'])
        outputs.append(dict(id='raw-'+str(i),channel='existing_language_generator',prompt=row['prompt'],expected=row['answer'],**reply,correct=bool(grade(row,reply['text'],reply['termination']=='model_eos'))))
    source='T oznacza prawdę, F oznacza fałsz, U oznacza brak rozstrzygnięcia. Stosujemy silną logikę trójstanową Kleene’a.'
    for i,row in enumerate(formal):
        reply=answer_source(model,tok,source,row['prompt'],max_tokens=20)
        outputs.append(dict(id='evidence-'+str(i),channel='new_evidence_generator',prompt=row['prompt'],expected=row['answer'],**reply,correct=bool(grade(row,reply['text'],reply['termination']=='model_eos'))))
    for i,(context,question,expected,kind) in enumerate(semantic):
        reply=answer_source(model,tok,context,question,max_tokens=32)
        outputs.append(dict(id='semantic-'+str(i),channel='contextual_logic',kind=kind,context=context,prompt=question,expected=expected,**reply,correct=normalized(reply['text'])==normalized(expected) and reply['termination']=='model_eos'))
    totals={channel:dict(correct=sum(r['correct'] for r in outputs if r['channel']==channel),total=sum(r['channel']==channel for r in outputs)) for channel in ('existing_language_generator','new_evidence_generator','contextual_logic')}
    report=dict(label=label,checkpoint=str(path.relative_to(W)),reference_answers_never_used_for_generation=True,generated_replies_used_for_training=False,results=totals,outputs=outputs)
    (O/(label+'.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    return report

baseline=inspect(W/'evidence-generator-20261026-v1/post-rollback-candidate.pt','baseline')
protected={r['id'] for r in baseline['outputs'] if r['correct']}
previous_severe=False;last_signature=None;start=time.monotonic()
print(json.dumps(dict(phase='baseline',results=baseline['results'],protected_actual_replies=len(protected))),flush=True)
(O/'policy.json').write_text(json.dumps(dict(every_saved_training_checkpoint=True,training_checkpoint_interval_updates=80,max_monitor_seconds=args.seconds,consecutive_severe_checks_to_stop=2,min_lost_protected_replies_to_stop=max(2,math.ceil(len(protected)*0.2)),smaller_dips_logged_without_rollback=True,baseline_checkpoint='evidence-generator-20261026-v1/post-rollback-candidate.pt',production_changed=False),indent=2),encoding='utf-8')
while time.monotonic()-start<args.seconds:
    path=R/'latest-training.pt'
    if path.exists():
        stat=path.stat();signature=(stat.st_mtime_ns,stat.st_size)
        if signature!=last_signature:
            try:
                # Copy bytes and release Windows file handle before loading.
                blob=path.read_bytes();cp=torch.load(io.BytesIO(blob),map_location='cpu',weights_only=True)
                step=int(cp['step']);snapshot=O/'snapshot.pt'
                temporary=O/'snapshot.tmp.pt';temporary.write_bytes(blob);temporary.replace(snapshot)
                del blob,cp
                current=inspect(snapshot,'step-'+str(step))
            except (OSError,EOFError,RuntimeError) as error:
                print(json.dumps(dict(phase='checkpoint_wait',error=str(error))),flush=True);time.sleep(5);continue
            current_correct={r['id'] for r in current['outputs'] if r['correct']}
            lost=sorted(protected-current_correct)
            severe=len(lost)>=max(2,math.ceil(len(protected)*0.2))
            record=dict(step=step,results=current['results'],baseline_results=baseline['results'],protected_actual_replies_retained=len(protected)-len(lost),protected_actual_replies_total=len(protected),lost_ids=lost,severe=severe,consecutive_severe=severe and previous_severe,training_stop_requested=False)
            if severe and previous_severe:
                (R/'STOP').write_text('Repeated severe regression in actual logical replies; see logic-monitor/latest.json.',encoding='utf-8')
                record['training_stop_requested']=True
            (O/'latest.json').write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
            print(json.dumps(record,ensure_ascii=False),flush=True)
            previous_severe=severe;last_signature=signature
    if (R/'result.json').exists():
        inspect(R/'candidate.pt','accepted-final')
        (O/'completed.json').write_text(json.dumps(dict(status='completed',monitor_only=True)),encoding='utf-8')
        break
    time.sleep(10)
