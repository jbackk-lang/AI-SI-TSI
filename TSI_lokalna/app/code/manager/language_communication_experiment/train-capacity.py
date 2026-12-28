import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pathlib import Path
import json,hashlib
from language_rehearsal import run,data
root=Path(__file__).resolve().parents[1]
protocol=dict(schema='tsi.capacity_protocol/1',seeds=[17,29,43],baseline_hidden=80,larger_hidden=192,only_architecture_change='Recurrent hidden width and dependent linear dimensions; same 32-dimensional token embedding, data, optimizer, learning rate, stopping rule and test split.',dataset_sha256=hashlib.sha256(json.dumps(data(),ensure_ascii=False,sort_keys=True).encode()).hexdigest(),scope='Repeated known synthetic tests for paired comparison, not a new independent language assessment. Replay has extra old examples, compute is not matched.')
(root/'capacity_protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
for seed in [17,29,43]:run(seed,root/f'rehearsal_capacity192/seed{seed}',hidden=192)
