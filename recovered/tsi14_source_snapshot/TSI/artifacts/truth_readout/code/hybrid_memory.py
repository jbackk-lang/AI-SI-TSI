"""Research bridge: existing SQLite incubator -> packed truth -> recurrent cache.

No second durable database. No inference of truth from a generated answer.
An explicit topic is required until topic selection is separately qualified.
"""
from contextlib import closing
from collections import OrderedDict
from dataclasses import dataclass
import copy,json,threading
import torch
from packed_conversation_memory import encode,decode,canonical,digest
from ternary_memory_word import FIELDS
from timdr_echo_memory import EchoMemory

@dataclass(frozen=True)
class DurableView:
 serialized:str
 checksum:str
 def restore(self):
  value=json.loads(self.serialized)
  if digest(value)!=self.checksum:raise ValueError('Snapshot integrity mismatch')
  decode(value['packed'])
  return value

class IncubatorTruthBridge:
 def __init__(self,incubator,max_records=4096):
  self.incubator=incubator;self.max_records=max_records
 def snapshot(self,profile,topic):
  self.incubator._profile(profile)
  if not isinstance(topic,str) or not topic:raise ValueError('Choose an explicit memory topic')
  with closing(self.incubator.connect()) as db:
   db.execute('BEGIN')
   p=db.execute('SELECT enabled FROM incubator_profiles WHERE profile=?',(profile,)).fetchone()
   t=db.execute('SELECT state FROM incubator_topics WHERE profile=? AND topic=?',(profile,topic)).fetchone()
   enabled=bool(p and p['enabled'] and t and t['state']=='ACTIVE')
   rows=[dict(r) for r in db.execute("SELECT * FROM incubator_entries WHERE profile=? AND topic=? AND state NOT IN ('ARCHIVED','SUPERSEDED') ORDER BY created,id LIMIT ?",(profile,topic,self.max_records+1))] if enabled else []
   revisions={row['id']:0 for row in rows}
   if rows:
    # A decision can select an older source. Creation order alone is not enough.
    events=db.execute('SELECT seq,after_rows FROM incubator_events WHERE profile=? AND undone=0 ORDER BY seq',(profile,))
    for event in events:
     for item in json.loads(event['after_rows']):
      if item.get('kind')!='topic' and item.get('id') in revisions:revisions[item['id']]=event['seq']
   db.commit()
  if len(rows)>self.max_records:raise ValueError('Topic too large; narrow its scope instead of silently dropping records')
  # A newer pending/rejected proposal blocks the older value of its slot.
  groups={}
  for row in sorted(rows,key=lambda r:(revisions[r['id']],r['created'],r['id'])):groups.setdefault(row['slot'] or row['id'],[]).append(row)
  selected=[];statuses=[]
  for key,items in groups.items():
   row=items[-1];detail=json.loads(row['detail'])
   conflict=any(item['state']=='CONFLICT' for item in items)
   value='U' if conflict else 'F' if row['state']=='REJECTED' or row['source_state']=='F' else 'T' if row['state']=='ACTIVE' and row['kind']=='fact' and row['semantic_state']=='T' and row['source_state']=='T' else 'U'
   roles=copy.deepcopy(detail.get('role_states',{f:('T' if row['kind']=='fact' and row['semantic_state']=='T' else 'U') for f in FIELDS}))
   if value!='T':roles['value']=value
   # Codec validation also rejects missing roles and reserved truth codes.
   frame=dict(id=row['id'],slot=key,topic=row['topic'],source=row['source'],seen=row['seen'],state=row['state'],kind=row['kind'])
   encode([frame],[roles]);selected.append(frame);statuses.append(roles)
  body=dict(profile=profile,topic=topic,enabled=enabled,packed=encode(selected,statuses))
  return DurableView(canonical(body),digest(body))

class RecurrentWorkspace:
 def __init__(self,width,retention=.5,max_slots=64,max_scopes=16):
  EchoMemory(width,retention)
  if type(max_slots) is not int or max_slots<1:raise ValueError('Positive working-slot limit required')
  if type(max_scopes) is not int or max_scopes<1:raise ValueError('Positive working-scope limit required')
  self.width=width;self.retention=retention;self.max_slots=max_slots;self.max_scopes=max_scopes;self.lock=threading.RLock();self._scopes=OrderedDict()
 def prepare(self,snapshot,vectorize,model_revision=None):
  body=snapshot.restore();frames,statuses=decode(body['packed']);scope=(body['profile'],body['topic'],model_revision)
  confirmed=[f for f,s in zip(frames,statuses) if all(s[k]=='T' for k in FIELDS)]
  if len(confirmed)>self.max_slots:raise ValueError('Working topic too large; narrow it before vectorizing')
  with self.lock:
   cache=self._scopes.setdefault(scope,{})
   self._scopes.move_to_end(scope)
   while len(self._scopes)>self.max_scopes:self._scopes.popitem(last=False)
   allowed={f['slot'] for f in confirmed}
   invalidated=[slot for slot in cache if slot not in allowed]
   for slot in invalidated:del cache[slot]
   reset=[];updates=0
   for frame in confirmed:
    slot=frame['slot'];identity=digest({k:frame[k] for k in ('id','source')});old=cache.get(slot)
    if old is None or old['identity']!=identity:
     reset.append(slot);old=dict(identity=identity,seen=0,memory=EchoMemory(self.width,self.retention),vector=vectorize(frame['source']).detach().clone());cache[slot]=old
    # Repeated reads do not manufacture rehearsal. Only observed user repeats.
    target=min(max(1,int(frame['seen'])),64)
    for _ in range(max(0,target-old['seen'])):
     old['memory'].observe(body['topic'],slot,old['vector'],frame['source'],'T');updates+=1
    old['seen']=target
   tensors=[]
   for frame in confirmed:
    row=cache[frame['slot']]['memory'].read(body['topic'],frame['slot'])
    tensors.extend([row['h1'],row['h2']])
   tokens=torch.stack(tensors).unsqueeze(0) if tensors else torch.empty(1,0,self.width)
   return dict(tokens=tokens.detach().clone(),frames=copy.deepcopy(confirmed),snapshot_sha256=snapshot.checksum,
    invalidated=invalidated,reset=reset,observations_applied=updates,enabled=body['enabled'],
    statuses=copy.deepcopy(statuses),records=copy.deepcopy(frames),profile=scope[0],topic=scope[1])

