"""Expose the rebuilt-decoder training in the existing local training monitor."""
import argparse,json,time
from pathlib import Path
W=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument('--run',default='evidence-generator-20261026-v1')
parser.add_argument('--session',type=int,default=94599)
args=parser.parse_args()
R=(W/args.run).resolve()
assert R.is_relative_to(W) and R.parent==W
protocol=json.loads((R/'protocol.json').read_text(encoding='utf-8'))
phase=('Wspólny trening: oba enkodery, H512, czytnik i dekoder' if (R/'integration-protocol.json').exists() else 'Evidence-conditioned generator and reader training')
path=W/'JOINT_DIALOGUE_ACTIVE_20261026.json'
start=time.monotonic()
while True:
    complete=(R/'result.json').exists()
    record=dict(run=R.name,status='completed' if complete else 'running',training_active=not complete,
                phase=phase,shell_session_id=args.session,
                production_changed=False,max_steps=protocol['max_steps'],training_time_limit_seconds=protocol['max_seconds'],
                stop_marker=str((R/'STOP').relative_to(W)),status_file=str((R/'progress.json').relative_to(W)),
                result_file=str((R/'result.json').relative_to(W)))
    path.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
    if complete:break
    if time.monotonic()-start>3600:
        record.update(status='needs_attention',training_active=False,phase='Training status requires checking')
        path.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
        break
    time.sleep(5)
