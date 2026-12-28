"""Resolve a selected glossary entry from the application's own published data."""
from functools import lru_cache
import json
import re

@lru_cache(maxsize=2)
def load(path,mtime):
    from pathlib import Path
    text=Path(path).read_text(encoding='utf-8-sig')
    match=re.search(r'<script[^>]*id=[\"\']math-glossary-data[\"\'][^>]*>(.*?)</script>',text,re.S)
    return {r['id']:r for r in json.loads(match.group(1))} if match else {}

def respond(root,ident,language):
    path=root/'dashboard/glossary.html';row=load(str(path),path.stat().st_mtime_ns).get(ident)
    en=language=='en'
    if row is None:return dict(status='needs_clarification',answer='Select a glossary entry first.' if en else 'Najpierw wybierz hasło ze słownika.')
    name=(row.get('en') or row.get('pl')) if en else (row.get('pl') or row.get('en'))
    definition=(row.get('definition_en') or row.get('definition_pl')) if en else (row.get('definition_pl') or row.get('definition_en'))
    example=(row.get('example_en') or row.get('example')) if en else (row.get('example') or row.get('example_en'))
    answer=name+'\n'+(definition or '')
    if example:answer+='\n'+('Example: ' if en else 'Przykład: ')+str(example)
    return dict(status='contextual_help',answer=answer,answer_method='glossary_entry_reference',reference_id=ident)
