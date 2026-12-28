"""Pin the actual serving reader used for the current v3 training inputs."""
from pathlib import Path
import hashlib,json,shutil,torch
from conversation_frame_reader import ConversationFrameReader
W=Path(__file__).resolve().parent;R=W/'unified-conversation-20261024-v3'
torch.set_num_threads(1)
source=W/'unified-conversation-reader-20261024-v2/reader.pt';target=R/'reader.pt'
rows=json.loads((R/'generator-data.json').read_text(encoding='utf-8'))['train']
reader=ConversationFrameReader(source)
for row in rows:
    text=row['prompt'].rsplit('Użytkownik: ',1)[1]
    assert reader.read(text)==row['reader_decision'],'Reader changed after training data preparation'
if target.exists():assert target.read_bytes()==source.read_bytes()
else:shutil.copy2(source,target)
record=dict(checkpoint='reader.pt',sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
            verified_training_decisions=len(rows),weights_changed=False)
(R/'reader-provenance.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
print(json.dumps(record))
