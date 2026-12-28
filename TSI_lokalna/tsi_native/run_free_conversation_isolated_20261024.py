"""Run the reusable conversation script against actual app with isolated DB."""
from pathlib import Path
import sys,tempfile,threading,json,torch
W=Path(__file__).resolve().parent;ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
sys.path.insert(0,str(ROOT));torch.set_num_threads(1)
import assistant
from store import Store
from server import make_server
from test_swobodnej_rozmowy_tsi import testuj
R=W/'free-conversation-20261024-v1'
with tempfile.TemporaryDirectory(prefix='tsi-free-conversation-') as temporary:
    assistant.Store=lambda ignored:Store(Path(temporary)/'memory.sqlite')
    server=make_server(0,ROOT);threading.Thread(target=server.serve_forever,daemon=True).start()
    try:rows,summary=testuj(f'http://127.0.0.1:{server.server_port}',R)
    finally:server.shutdown();server.server_close()
summary.update(actual_application=True,isolated_conversation_store=True,
               reader='mood-admission and source-scoped entity context deployed',
               newest_research_language_weights_deployed=False)
(R/'podsumowanie.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False),flush=True)
