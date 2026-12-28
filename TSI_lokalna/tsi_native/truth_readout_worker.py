"""Private local worker: validated neural F/U wording from a durable snapshot."""
from pathlib import Path
import contextlib,hashlib,json,re,sqlite3,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'code'))
with contextlib.redirect_stdout(sys.stderr):
 import torch
 from ternary_readout_decoder import restore_readout
 from ternary_memory_word import pack
 from hybrid_memory import IncubatorTruthBridge
 from adaptive_conversation_context import build_prompt
 manifest=json.loads((ROOT/'model.json').read_text(encoding='utf-8'))
 path=ROOT/manifest['checkpoint']
 if path.parent!=ROOT or hashlib.sha256(path.read_bytes()).hexdigest()!=manifest['sha256']:raise ValueError('Truth checkpoint integrity mismatch')
 torch.set_num_threads(2)
 runtime,guard=restore_readout(torch.load(path,map_location='cpu',weights_only=True))
 device='cuda' if torch.cuda.is_available() else 'cpu'
 runtime.encoders.to(device).eval();runtime.decoder.to(device).eval()
class ReadOnlyMemory:
 def __init__(self,path):self.path=Path(path)
 @staticmethod
 def _profile(profile):
  if not isinstance(profile,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',profile):raise ValueError('Invalid profile')
 def connect(self):
  db=sqlite3.connect(self.path.resolve().as_uri()+'?mode=ro',uri=True,timeout=10);db.row_factory=sqlite3.Row;return db
for line in sys.stdin:
 request={}
 try:
  request=json.loads(line);text=request['text']
  if not isinstance(text,str) or not 0<len(text)<=12000:raise ValueError('Invalid question')
  with contextlib.redirect_stdout(sys.stderr):
   snapshot=IncubatorTruthBridge(ReadOnlyMemory(request['database'])).snapshot(request['profile'],request['topic'])
   from packed_conversation_memory import decode
   view=snapshot.restore();frames,states=decode(view['packed'])
   if len(frames)!=1 or states[0]['value'] not in ('F','U'):
    result=dict(applicable=False)
   else:
    status=states[0]['value'];word=pack(0,states[0])
    state=dict(turns=[],events=[],uncertain=[],version=0,relational=[])
    prompt,_=build_prompt(state,text,'relation',runtime.tokenizer)
    answer=runtime.answer(prompt,decoder_text=prompt,readout_word=word,max_new_tokens=64)
    guard.verify()
    # Check the bounded semantic contract; never replace a failed neural answer.
    valid=answer['ended_with_eos'] and answer['text']==manifest['outputs'][status]
    result=dict(applicable=valid,answer=answer['text'] if valid else None,status=status,
     neural_output_valid=valid,snapshot_sha256=snapshot.checksum,source_ids=[f['id'] for f in frames],
     model_sha256=manifest['sha256'],source_text_forwarded=False,neural_generated=True,device=device)
  response=dict(id=request.get('id'),result=result)
 except Exception as error:response=dict(id=request.get('id'),error=type(error).__name__)
 print(json.dumps(response,ensure_ascii=True),flush=True)
