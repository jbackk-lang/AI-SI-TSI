from pathlib import Path
import json,subprocess,sys,os,threading,queue,atexit
class MathService:
 def __init__(self,root):
  self.root=Path(root).resolve();self.lock=threading.RLock();self.process=None;atexit.register(self.close)
 def close(self):
  with self.lock:
   process=self.process;self.process=None
   if process is not None:
    try:process.stdin.close()
    except OSError:pass
    try:process.wait(timeout=2)
    except subprocess.TimeoutExpired:process.kill();process.wait()
    process.stdout.close()
 def _start(self):
  if self.process is not None and self.process.poll() is None:return
  self.close();self.responses=queue.Queue();messages=self.responses
  self.process=subprocess.Popen([sys.executable,'-X','utf8','-B',str(self.root/'worker.py'),'--serve'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding='utf-8',bufsize=1,cwd=self.root,env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1'))
  process=self.process
  def read():
   try:
    for line in process.stdout:messages.put(line)
   finally:messages.put(None)
  threading.Thread(target=read,daemon=True).start()
 def run(self,operation,params):
  with self.lock:
   self._start()
   try:
    self.process.stdin.write(json.dumps({'schema':'tsi.math/1','operation':operation,'params':params})+'\n');self.process.stdin.flush()
    raw=self.responses.get(timeout=45 if operation in ('solve','equation_study') else 150)
    if raw is None:raise ValueError('Proces modułu matematycznego TSI zakończył pracę.')
    reply=json.loads(raw)
   except queue.Empty:
    self.close();raise ValueError('Przekroczono limit modułu matematycznego TSI.') from None
   except (OSError,ValueError):
    self.close();raise ValueError('Niepoprawna odpowiedź modułu matematycznego TSI.') from None
   if reply.get('schema')!='tsi.math/1':self.close();raise ValueError('Niezgodna wersja modułu matematycznego.')
   if 'error' in reply:raise ValueError(reply['error'])
   return reply['result']
