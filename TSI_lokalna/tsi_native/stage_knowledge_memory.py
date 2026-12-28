from pathlib import Path
ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));W=Path(__file__).parent
s=(ROOT/'backups/before-knowledge-routing-2026-10-21/context_memory.py').read_text(encoding='utf-8')
needle="kinds=SOURCE_KINDS if allow_documents else ('conversation_text',)"
assert s.count(needle)==1
s=s.replace(needle,"kinds=SOURCE_KINDS if allow_documents else ('conversation_text','web_source')")
(W/'knowledge-deploy/context_memory.py').write_text(s,encoding='utf-8')
