from pathlib import Path
import hashlib,json,torch
from ternary_readout_decoder import restore_readout
from memory_incubator import MemoryIncubator
from hybrid_memory import IncubatorTruthBridge,RecurrentWorkspace
from hybrid_memory_conversation import HybridMemoryConversation
W=Path(__file__).resolve().parent;R=W/'hybrid-memory-20261024';P=R/'trained-readout'
torch.set_num_threads(2);record=json.loads((P/'result.json').read_text());path=P/'candidate.pt'
assert hashlib.sha256(path.read_bytes()).hexdigest()==record['sha256']
runtime,guard=restore_readout(torch.load(path,map_location='cpu',weights_only=True))
conversation=HybridMemoryConversation(runtime,IncubatorTruthBridge(MemoryIncubator(R/'neural-trained/memory.sqlite')),RecurrentWorkspace(runtime.decoder.context_width),guard)
answer=conversation.reply('Jaki kolor ma plecak Ewy?','ewa','person')
assert answer['answer']=='Ta informacja została odrzucona.'
assert answer['memory']['confirmed']==0 and answer['memory']['recurrent_tokens']==0
assert answer['generation']['truth_readout_input'] and not answer['generation']['ternary_memory_input']
result=dict(passed=True,checkpoint_sha256=record['sha256'],encoder_revision=conversation.encoder_revision,
 answer=answer['answer'],rejected_content_not_forwarded=True,truth_readout_without_source=True,production_changed=False)
(R/'reload-check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False))
