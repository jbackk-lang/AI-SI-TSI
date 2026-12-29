"""Lossless PC_TIMDR-inspired truth words for research conversation state.

Only four role-status tags are packed. Numeric values and the original semantic
frames remain untouched. Pages prevent address aliasing after the 252nd entry.
The checksum checks storage integrity, not the truth of user statements.
"""
import base64,copy,hashlib,json
from dataclasses import dataclass
from ternary_memory_word import FIELDS,pack,unpack

def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(value):return hashlib.sha256(canonical(value).encode('utf-8')).hexdigest()

@dataclass(frozen=True)
class PackedSnapshot:
 serialized:str
 checksum:str
 def restore(self):return decode(json.loads(self.serialized))

def encode(frames,states=None):
 if not isinstance(frames,list) or any(not isinstance(f,dict) for f in frames):raise ValueError('Expected semantic frames')
 if states is None:states=[{key:'U' for key in FIELDS} for _ in frames]
 if not isinstance(states,list) or len(states)!=len(frames):raise ValueError('Role-state count mismatch')
 words=bytearray()
 for i,row in enumerate(states):words.extend(pack(i%252,row).to_bytes(2,'little'))
 body=dict(schema='tsi.packed.memory/1',frames=copy.deepcopy(frames),words=base64.b64encode(words).decode('ascii'))
 return {**body,'sha256':digest(body)}

def decode(record):
 if not isinstance(record,dict) or set(record)!={'schema','frames','words','sha256'} or record.get('schema')!='tsi.packed.memory/1':raise ValueError('Invalid packed memory schema')
 body={k:v for k,v in record.items() if k!='sha256'}
 if record['sha256']!=digest(body):raise ValueError('Packed memory integrity mismatch')
 if not isinstance(record['frames'],list) or any(not isinstance(row,dict) for row in record['frames']):raise ValueError('Invalid semantic frames')
 try:words=base64.b64decode(record['words'],validate=True)
 except (ValueError,TypeError):raise ValueError('Invalid memory word encoding') from None
 if len(words)!=2*len(record['frames']):raise ValueError('Memory word count mismatch')
 states=[]
 for i in range(len(record['frames'])):
  row=unpack(int.from_bytes(words[2*i:2*i+2],'little'))
  if row.address!=i%252:raise ValueError('Memory word address mismatch')
  states.append({key:getattr(row,key) for key in FIELDS})
 return copy.deepcopy(record['frames']),states

def freeze(record):
 decode(record)
 return PackedSnapshot(canonical(record),record['sha256'])

def preserve_states(old_frames,old_states,new_frames):
 # Stable queues also preserve statuses when identical source frames repeat.
 queues={}
 for frame,status in zip(old_frames,old_states):queues.setdefault(canonical(frame),[]).append(copy.deepcopy(status))
 result=[]
 for frame in new_frames:
  queue=queues.get(canonical(frame),[])
  result.append(queue.pop(0) if queue else {key:'U' for key in FIELDS})
 return result
