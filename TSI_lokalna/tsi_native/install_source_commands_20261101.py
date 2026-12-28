import ast,shutil
from pathlib import Path
ROOT=Path(__file__).parent
APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
backup=APP/'backups/before-source-commands-20261101';backup.mkdir(exist_ok=True)
for name in ('assistant.py','grounded_sentence_service.py'):
    if not (backup/name).exists():shutil.copy2(APP/name,backup/name)
shutil.copy2(ROOT/'grounded_sentence_service.py',APP/'grounded_sentence_service.py')
path=APP/'assistant.py';text=path.read_text(encoding='utf-8')
if 'native_source_result=' not in text:
    text=text.replace("  mode=data.get('mode','auto')\n", "  mode=data.get('mode','auto')\n  from grounded_sentence_service import command as native_source_command\n  native_source_result=native_source_command(self,text,data,session) if mode=='auto' else None\n",1)
    text=text.replace("context_result=context_turn(self,text,data,session) if mode=='auto' and not procedural else None", "context_result=context_turn(self,text,data,session) if mode=='auto' and not procedural and native_source_result is None else None",1)
    text=text.replace('lexical=None if context_result is not None or', 'lexical=None if native_source_result is not None or context_result is not None or',1)
    text=text.replace('result=context_result if context_result is not None else', 'result=native_source_result if native_source_result is not None else context_result if context_result is not None else',1)
text=text.replace('2026-11-01-grounded-1','2026-11-01-source-commands-1')
text=text.replace('2026-11-01-source-commands-1','2026-11-01-source-relations-3')
ast.parse(text);path.write_text(text,encoding='utf-8')
print('Source command route installed; previous files backed up.')
