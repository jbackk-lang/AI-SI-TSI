"""Explicit local comparison variant; never changes the accepted model registry."""
from pathlib import Path
import hashlib,json,sys
import torch
from research_model_runtime import _restore_raw
from conversation_frame_reader import ConversationFrameReader
from unified_conversation import UnifiedConversation

W=Path(__file__).resolve().parent
APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))

def load_variant(meaning_solver=None,run='unified-conversation-20261024-v1'):
    if run in ('language-foundation-20261024-v1/turn-role-alignment-2','language-foundation-20261024-v1/current-query-memory-1','language-foundation-20261024-v1/history-memory-1','language-foundation-20261024-v1/history-memory-2'):
        return _load_folder_variant(meaning_solver,run)
    if run not in ('unified-conversation-20261024-v1','unified-conversation-20261024-v2','unified-conversation-20261024-v3','unified-conversation-20261024-v3-rehearsal','language-foundation-20261024-v1/run-2','language-foundation-20261024-v1/context-1','language-foundation-20261024-v1/context-full-1','language-foundation-20261024-v1/joint-context-1','language-foundation-20261024-v1/joint-context-2','language-foundation-20261024-v1/current-turn-alignment-1','language-foundation-20261024-v1/turn-role-alignment-1'):raise ValueError('Unknown comparison run')
    return _load_folder_variant(meaning_solver,run)

def _load_folder_variant(meaning_solver,run):
    folder=W/run
    record=json.loads((folder/'generator-result.json').read_text(encoding='utf-8'))
    checkpoint=(folder/record['checkpoint']).resolve()
    if not checkpoint.is_relative_to(folder.resolve()):raise ValueError('Checkpoint outside variant directory')
    if hashlib.sha256(checkpoint.read_bytes()).hexdigest()!=record['sha256']:raise ValueError('Checkpoint digest mismatch')
    raw,guard=_restore_raw(torch.load(checkpoint,weights_only=True,map_location='cpu'))
    raw.encoders.requires_grad_(False);raw.decoder.requires_grad_(False)
    reader_path=W/'unified-conversation-reader-20261024-v2/reader.pt'
    if run.startswith(('unified-conversation-20261024-v3','language-foundation-20261024-v1')):
        reader_record=json.loads((folder/'reader-provenance.json').read_text(encoding='utf-8'))
        reader_path=(folder/reader_record['checkpoint']).resolve()
        if not reader_path.is_relative_to(folder.resolve()):raise ValueError('Reader outside variant directory')
        if hashlib.sha256(reader_path.read_bytes()).hexdigest()!=reader_record['sha256']:raise ValueError('Reader digest mismatch')
    reader_sha=hashlib.sha256(reader_path.read_bytes()).hexdigest()
    record={**record,'reader_sha256':reader_sha,
            'reader_fresh_check':'8/17' if reader_sha=='3503e0362591e7116d85fdae72c18857582590ec6b20f77f628b0c993e0e30a1' else 'not_measured_for_this_reader','variant_only':True}
    return UnifiedConversation(raw,ConversationFrameReader(reader_path),guard,meaning_solver),record

def application_class(base,conversation,record):
    """Same UI and explicit tools; auto mode has one conversation path.

    State is persisted under a new key, scoped by the existing session cookie.
    This subclass is selected only by the separate comparison server process.
    """
    class ComparisonAssistant(base):
        def status(self):
            return {**super().status(),'comparison_variant':record}
        def handle(self,data,session='local'):
            if not isinstance(data,dict):raise ValueError('Expected message object')
            if data.get('mode','auto')!='auto':return super().handle(data,session)
            text=data.get('text','')
            if not isinstance(text,str) or not text.strip() or len(text)>12000:raise ValueError('Invalid message')
            if data.get('response_language','pl')!='pl':raise ValueError('Comparison curriculum currently supports Polish')
            result,state=conversation.reply(text,self.store.state(session,'unified_conversation_v1'))
            result['comparison_variant']=record
            self.store.state(session,'unified_conversation_v1',state)
            self.store.log(session,{'text':text,'mode':'auto'},result)
            return result
    return ComparisonAssistant

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8792)
    args=parser.parse_args()
    torch.set_num_threads(1)
    sys.path.append(str(APP))
    from language_service import LanguageService
    from meaning_solver import MeaningSolver
    from store import Store
    import assistant,server
    conversation,record=load_variant(MeaningSolver(LanguageService(APP).morphology()))
    assistant.Store=lambda ignored:Store(W/'unified-conversation-20261024-v1/panel-memory.sqlite')
    server.Assistant=application_class(assistant.Assistant,conversation,record)
    local=server.make_server(args.port,APP)
    print(f'Comparison only: http://127.0.0.1:{local.server_port}; default panel unchanged.',flush=True)
    try:local.serve_forever()
    finally:local.server_close()
