"""Continuous bounded rounds on one integrated TSI; stop on request or damage."""
import argparse,json,os,subprocess,sys,time
from pathlib import Path

W=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument('--current',default='integrated-joint-20261026-v3')
args=parser.parse_args()
current=(W/args.current).resolve();assert current.parent==W and current.exists()
state=W/'CIAGLY_TRENING_TSI.json';lock=W/'CIAGLY_TRENING_TSI.lock';stop=W/'STOP_CIAGLEGO_TRENINGU_TSI'
try:
    with lock.open('x',encoding='utf-8') as f:f.write(json.dumps(dict(pid=os.getpid())))
except FileExistsError:raise SystemExit('Continuous TSI controller already has a lock; check the running monitor.')
round_number=0
def report(status,**extra):
    record=dict(status=status,current_run=current.name,controller_pid=os.getpid(),round_number=round_number,
       continuous_until_stop=True,one_integrated_model=True,weights_and_optimizer_preserved=True,
       pause_every_updates=10,pause_seconds=3,consolidation_every_updates=10,consolidation_updates=2,
       consolidation_learning_rate_factor=0.25,stop_marker=stop.name,production_changed=False,**extra)
    state.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(record,ensure_ascii=False),flush=True)

try:
    report('waiting_for_running_round')
    wait_start=time.monotonic()
    while not (current/'result.json').exists():
        if stop.exists():
            (current/'STOP').write_text('User stopped continuous training.',encoding='utf-8')
            report('stop_requested');raise SystemExit(0)
        if (current/'STOP').exists():report('stopped_by_round_marker');raise SystemExit(0)
        if time.monotonic()-wait_start>7200:report('needs_attention_running_round_timeout');raise SystemExit(1)
        time.sleep(5)
    import torch
    torch.set_num_threads(1)
    while not stop.exists():
        progress=json.loads((current/'progress.json').read_text(encoding='utf-8'))
        if (current/'STOP').exists():report('stopped_by_round_marker');break
        if progress.get('prior_roles_retained',0)<116 or progress.get('language_retained',0)<32:
            report('stopped_severe_regression');break
        reference=current/'candidate.pt';working=current/'latest-training.pt'
        if not reference.exists() or not working.exists():report('failed_missing_checkpoint');break
        protocol=json.loads((current/'logic-protocol.json').read_text(encoding='utf-8'))
        old_reference=Path(protocol['accepted_reference'])
        if not old_reference.is_absolute():old_reference=W/old_reference
        old_reference=old_reference.resolve();assert old_reference.is_relative_to(W)
        candidate=torch.load(reference,map_location='cpu',weights_only=True)
        old=torch.load(old_reference,map_location='cpu',weights_only=True)
        same=candidate['weights'].keys()==old['weights'].keys() and all(torch.equal(v,old['weights'][n]) for n,v in candidate['weights'].items())
        del candidate,old
        prior=current;round_number+=1
        # Time is an opaque unique folder suffix, not a user-facing date.
        current=W/('integrated-continuous-'+str(int(time.time()))+'-'+str(round_number))
        assert not current.exists()
        command=[sys.executable,'-X','utf8','-B',str(W/'train_evidence_generator_20261026.py'),
          '--run',current.name,'--integrated','--resume',str(working),'--accepted-reference',str(reference),
          '--logic-lessons','--seconds','1800','--steps','2000','--calibration-steps','0',
          '--reader-lr','0.000001','--encoder-lr','0.0000001','--pause-every','10','--pause-seconds','3',
          '--consolidation-every','10','--consolidation-updates','2']
        if same:command+=['--baseline-cache',str(prior)]
        report('starting_next_round',previous_run=prior.name,reuse_exact_reference=same)
        training=subprocess.Popen(command,cwd=W)
        while not (current/'protocol.json').exists() and training.poll() is None:time.sleep(1)
        watcher=None
        if (current/'protocol.json').exists():
            watcher=subprocess.Popen([sys.executable,'-X','utf8','-B',str(W/'watch_evidence_training_20261026.py'),'--run',current.name,'--session','0'],cwd=W)
        report('training',training_pid=training.pid,previous_run=prior.name)
        begin=time.monotonic();timed_out=False
        while training.poll() is None:
            if stop.exists() or time.monotonic()-begin>7200:
                timed_out=not stop.exists()
                (current/'STOP').write_text('Controller stop requested.' if not timed_out else 'Controller round timeout.',encoding='utf-8')
            time.sleep(2)
        code=training.returncode
        if watcher:
            try:watcher.wait(timeout=15)
            except subprocess.TimeoutExpired:watcher.terminate()
        if code or timed_out:report('failed' if code else 'stopped_timeout',exit_code=code);break
        report('round_completed',exit_code=code)
        if stop.exists():break
        # Short inter-round rest; no new data or external network requests.
        time.sleep(5)
    if stop.exists():report('stopped_by_user')
except Exception as error:
    report('failed',error=str(error));raise
finally:
    if lock.exists():
        owner=json.loads(lock.read_text(encoding='utf-8'))
        if owner.get('pid')==os.getpid():lock.unlink()
