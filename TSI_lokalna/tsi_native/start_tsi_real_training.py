"""Resume the actual data queue; double-clicks attach to the running monitor."""
import argparse,json,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path
W=Path(__file__).resolve().parent
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--seconds',type=int,default=7200);args=parser.parse_args();lock=W/'TRAINING_START.lock'
 try:
  with lock.open('x',encoding='utf-8') as stream:stream.write('Starting one training process')
 except FileExistsError:
  print('Trwa uruchamianie treningu. Otworz PODGLAD_TRENINGU_TSI.bat.');return
 monitor=False;command=None
 try:
  statepath=W/'JOINT_DIALOGUE_ACTIVE_20261026.json'
  try:state=json.loads(statepath.read_text(encoding='utf-8-sig'))
  except (OSError,ValueError):state={}
  if state.get('status') in ('starting','running','evaluating'):
   monitor=True
  else:
   name=datetime.now(timezone.utc).strftime('natural-qa-%Y%m%d-%H%M%S')
   checkpoints=[p for p in W.glob('natural-qa-*/latest-training.pt') if p.is_file()];resume=max(checkpoints,key=lambda p:p.stat().st_mtime) if checkpoints else None
   command=[sys.executable,'-X','utf8','-B',str(W/'train_natural_qa_v2_20261026.py'),'--run-name',name,'--seconds',str(args.seconds),'--steps','10000','--train-limit','0','--backbone-lr','0.00005','--head-lr','0.00015','--foundation']
   if resume:command+=['--resume',str(resume.relative_to(W))]
   statepath.write_text(json.dumps(dict(run=name,status='starting',training_active=False,phase='Preparing real Polish text training',stop_marker=name+'/STOP',production_changed=False),indent=2),encoding='utf-8')
 finally:lock.unlink()
 if monitor:
  print('Trening juz trwa. Otwieram podglad, bez uruchamiania drugiej kopii.')
  subprocess.run(['cmd','/d','/c','call',str(W/'PODGLAD_TRENINGU_TSI.bat')],cwd=W);return
 print('Uczenie pelnych tekstow i odpowiedzi. Stop: PRZERWIJ_TRENING_JEZYKA_TSI.bat',flush=True)
 result=subprocess.run(command,cwd=W)
 if result.returncode:
  current=json.loads(statepath.read_text(encoding='utf-8-sig'))
  if current.get('run')==name:
   current.update(status='failed',training_active=False,phase='Training process returned an error; previous application model unchanged');statepath.write_text(json.dumps(current,indent=2),encoding='utf-8')
 raise SystemExit(result.returncode)
if __name__=='__main__':main()
