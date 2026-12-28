"""Scoped F/U deployment; existing application operations remain authoritative."""
from pathlib import Path
from contextlib import closing
import atexit,json,os,queue,subprocess,sys,threading,uuid

class TruthReadoutService:
 def __init__(self,app,bundle=None):
  self.app=app;self.bundle=Path(bundle) if bundle else app.root/app.config.get('truth_readout',{}).get('bundle','artifacts/truth_readout')
  self.process=None;self.lock=threading.RLock();atexit.register(self.close)
 def describe(self):
  try:
   record=json.loads((self.bundle/'model.json').read_text(encoding='utf-8'))
   return dict(configured=True,enabled=record.get('enabled') is True,scope='focused_memory_F_U',model_sha256=record['sha256'],loaded=self.process is not None and self.process.poll() is None)
  except (OSError,ValueError,KeyError):return dict(configured=False,enabled=False)
 def close(self):
  with self.lock:
   process=self.process;self.process=None
   if process is not None:
    if process.poll() is None:
     process.terminate()
     try:process.wait(timeout=3)
     except subprocess.TimeoutExpired:process.kill();process.wait(timeout=3)
    for stream in (process.stdin,process.stdout):
     if stream:stream.close()
 def request(self,payload):
  with self.lock:
   if self.process is None or self.process.poll() is not None:
    self.close();responses=queue.Queue();self.responses=responses
    logpath=Path(self.app.store.path).parent/'truth-readout-worker.log'
    with logpath.open('ab') as log:
     self.process=subprocess.Popen([sys.executable,'-X','utf8','-B',str(self.bundle/'worker.py')],
      stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,text=True,encoding='utf-8',bufsize=1,cwd=self.bundle,
      env=dict(os.environ,OMP_NUM_THREADS='2',MKL_NUM_THREADS='2',PYTHONDONTWRITEBYTECODE='1'),creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    process=self.process
    def reader():
     try:
      for line in process.stdout:responses.put(line)
     finally:responses.put(None)
    threading.Thread(target=reader,daemon=True).start()
   identifier=uuid.uuid4().hex
   try:
    self.process.stdin.write(json.dumps(dict(payload,id=identifier),ensure_ascii=True)+'\n');self.process.stdin.flush()
    raw=self.responses.get(timeout=90)
    if raw is None:raise ValueError('Truth worker stopped')
    reply=json.loads(raw)
    if reply.get('id')!=identifier or 'error' in reply:raise ValueError('Truth inference failed')
    return reply['result']
   except (OSError,ValueError,queue.Empty):self.close();raise ValueError('Truth inference unavailable') from None
 def apply(self,text,data,session,profile,result):
  config=self.describe()
  if not config.get('enabled'):
   self.close();return result
  if data.get('mode','auto')!='auto' or data.get('use_material') is True:return result
  from memory_incubator_service import QUESTION,fold
  incubator=self.app.incubator()
  if incubator.protected_result(result) or not ('?' in text or QUESTION.match(fold(text.strip()))):return result
  focus=self.app.store.state(session,'incubator_context_v1') or {}
  topic=focus.get('topic')
  if not topic or not incubator.memory.is_enabled(profile):return result
  # Require source-related terms; a focused topic does not bind every question.
  with closing(incubator.memory.connect()) as db:
   rows=db.execute("SELECT state,semantic_state,source_state,tokens FROM incubator_entries WHERE profile=? AND topic=? AND state NOT IN ('ARCHIVED','SUPERSEDED')",(profile,topic)).fetchall()
  terms=set(incubator.terms(text))
  if not any(len(terms&set(row['tokens'].split()))>=2 and (row['state']!='ACTIVE' or row['semantic_state']!='T' or row['source_state']!='T') for row in rows):return result
  try:reply=self.request(dict(text=text,database=str(incubator.memory.path.resolve()),profile=profile,topic=topic))
  except (ValueError,OSError):
   result['truth_readout']=dict(used=False,status='unavailable',previous_result_preserved=True);return result
  if not reply.get('applicable'):
   result['truth_readout']=dict(used=False,status='not_qualified',previous_result_preserved=True);return result
  return dict(status='memory_information_rejected' if reply['status']=='F' else 'needs_clarification',
   answer=reply['answer'],answer_language='pl',truth_readout=dict(reply,used=True,scope='focused_memory_F_U'),
   memory_incubator=result.get('memory_incubator',{}),memory_evidence_state=reply['status'])
