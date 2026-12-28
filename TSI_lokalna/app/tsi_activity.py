"""Thread-safe, profile-scoped activity without retaining conversation content."""
import threading,time
from contextlib import contextmanager
PHASES={'tsi','solver','local','ai','wikipedia','search'}
class Activity:
 def __init__(self):self.lock=threading.Lock();self.rows={}
 def _row(self,profile):
  if profile not in self.rows:
   for key,row in sorted(self.rows.items(),key=lambda pair:pair[1]['updated']):
    if len(self.rows)<256:break
    if not row['count']:self.rows.pop(key,None)
   self.rows[profile]=dict(phase='idle',count=0,used=[],error=False,updated=time.monotonic())
  return self.rows[profile]
 def phase(self,profile,phase):
  if phase not in PHASES:return
  with self.lock:
   row=self._row(profile);row['phase']=phase;row['updated']=time.monotonic()
   if phase not in row['used']:row['used'].append(phase)
 def status(self,profile):
  with self.lock:
   row=self.rows.get(profile,{})
   return dict(schema='tsi.activity/1',phase=row.get('phase','idle'),busy=bool(row.get('count')),used=list(row.get('used',[])),error=bool(row.get('error')))
 @contextmanager
 def track(self,profile,phase='tsi'):
  with self.lock:
   row=self._row(profile)
   if not row['count']:row.update(phase=phase,used=[phase],error=False)
   row['count']+=1
  try:yield
  except Exception:
   with self.lock:self._row(profile)['error']=True
   raise
  finally:
   with self.lock:
    row=self._row(profile);row['count']=max(0,row['count']-1);row['updated']=time.monotonic()
    if not row['count']:row['phase']='idle'
