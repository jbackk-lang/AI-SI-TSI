"""Isolated reader with one bounded restart for process/transport failures."""
from pathlib import Path
import json,os,subprocess,sys,time,errno
ROOT=Path(__file__).resolve().parents[2]

def _log(attempt,reason,retry,returncode=None,detail=None):
 from datetime import datetime,timezone
 try:
  folder=ROOT/'runtime';folder.mkdir(parents=True,exist_ok=True)
  with (folder/'tsi-reader-errors.jsonl').open('a',encoding='utf-8') as stream:
   stream.write(json.dumps({'utc':datetime.now(timezone.utc).isoformat(),'attempt':attempt,'reason':reason,'retry':retry,'returncode':returncode,'detail':detail})+'\n')
 except OSError:pass

def read(request):
 text=request.get('description','')
 if not isinstance(text,str) or len(text)>1500:return None
 worker=ROOT/'code/tsi_universal/native_validator.py';payload=json.dumps(request)
 env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
 deadline=time.monotonic()+45
 for attempt in (1,2):
  remaining=deadline-time.monotonic()
  if remaining<=0:raise ValueError('Odczyt TSI przekroczył łączny limit 45 sekund.')
  try:
   process=subprocess.run([sys.executable,'-X','utf8','-B',str(worker)],input=payload,capture_output=True,text=True,encoding='utf-8',timeout=remaining,env=env,cwd=worker.parent)
  except subprocess.TimeoutExpired:
   _log(attempt,'timeout',False)
   raise ValueError('Odczyt TSI przekroczył łączny limit 45 sekund.') from None
  except OSError as error:
   transient=error.errno in (errno.EAGAIN,errno.EBUSY,errno.EACCES) or getattr(error,'winerror',None) in (5,32,33)
   retry=transient and attempt==1
   _log(attempt,'temporary_launch_error' if transient else 'launch_error',retry)
   if retry:continue
   raise ValueError('Nie udało się uruchomić czytnika TSI.') from error
  try:result=json.loads(process.stdout)
  except (ValueError,TypeError):result='invalid_transport'
  structured=isinstance(result,dict) and 'error' in result
  if structured:
   transient=result.get('error_kind')=='transient_storage';retry=transient and attempt==1
   _log(attempt,'transient_storage' if transient else 'worker_application_error',retry,process.returncode,str(result.get('error'))[:500] if transient else None)
   if retry:continue
   raise ValueError('Błąd czytnika TSI. Sprawdź dane lub lokalny dziennik.')
  if process.returncode or (result is not None and not isinstance(result,dict)):
   retry=attempt==1;_log(attempt,'process_failure' if process.returncode else 'invalid_transport',retry,process.returncode)
   if retry:continue
   raise ValueError('Czytnik TSI nie odpowiedział poprawnie po ponownym uruchomieniu.')
  if attempt==2:_log(attempt,'recovered',False,0)
  return result
