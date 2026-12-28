from pathlib import Path
import shutil
W=Path(__file__).resolve().parent;R=W/'dialogue-evidence-20261024-v1';p=W/'unified_conversation.py'
s=p.read_text(encoding='utf-8');start=s.index('def prompt_for(');end=s.index('\nclass UnifiedConversation:',start)
backup=R/'unified_conversation_before_budget_fix.py'
if not backup.exists():shutil.copy2(p,backup)
s=s[:start]+'''def prompt_for(state,text,goal,tokenizer=None,max_tokens=220,role_tokens=False):
    from adaptive_conversation_context import build_prompt
    return build_prompt(state,text,goal,tokenizer,max_tokens,role_tokens)

'''+s[end:]
p.write_text(s,encoding='utf-8');print('Removed the fixed two-fact/four-turn limit in the research conversation path.')
