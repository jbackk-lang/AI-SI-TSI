import ast
from pathlib import Path
ROOT=Path(__file__).parent
APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
OUT=ROOT/'conversation-fix-20261102'
OUT.mkdir(exist_ok=True)
source=(APP/'assistant.py').read_text(encoding='utf-8')
anchor="  contract_result=request_contract_route(self,text,data,session) if mode=='auto' else None"
replacement="  from conversation_control import route as conversation_control_route\n  control_result=conversation_control_route(self,text,data,session) if mode=='auto' else None\n  contract_result=control_result if control_result is not None else request_contract_route(self,text,data,session) if mode=='auto' else None"
assert source.count(anchor)==1
source=source.replace(anchor,replacement)
ast.parse(source)
(OUT/'assistant.py').write_text(source,encoding='utf-8')
source=(APP/'grounded_sentence_service.py').read_text(encoding='utf-8')
anchor="    if is_reset(text) or re.match(r'(?i)^\\s*(?:przeczytaj|read)\\s*:',text):\n        app.store.state(session,'source_generator_v3',{})\n        return None"
replacement="""    if is_reset(text):
        app.store.state(session,'source_generator_v3',{})
        return None
    read_match=re.match(r'(?is)^\\s*(?:przeczytaj|read)\\s*:\\s*(.+)',text)
    if read_match:
        # A source and its question may arrive in the same turn. Store only
        # the source as evidence, then pass the question to the real reader.
        pair=re.fullmatch(r'(?is)(.+[.!])\\s+((?:co|dlaczego|czemu|what|why|jaki)\\b.*?\\?)\\s*',read_match[1])
        app.store.state(session,'source_generator_v3',{})
        if not pair:return None
        source,question=pair.groups()
        state=dict(intent='context',text=source,source_text=source,missing=[],language=language)
        app.dialogue.save(session,state,'',intent='context')
        text=question
""".rstrip()
assert source.count(anchor)==1
source=source.replace(anchor,replacement)
ast.parse(source)
(OUT/'grounded_sentence_service.py').write_text(source,encoding='utf-8')
(OUT/'conversation_control.py').write_bytes((ROOT/'conversation_control_20261102.py').read_bytes())
source=(ROOT/'native_source_commands_20261101.py').read_text(encoding='utf-8')
source=source.replace("requested=[r for r in lexicon().analyse(match[1]) if r['lemma']=='robić' and r['features'].get('pos')=='fin']",
 "requested=[r for r in lexicon().analyse(match[1]) if r['features'].get('pos')=='fin' and r['features'].get('tense')=='present']")
source=source.replace("return dict(actor=actor,number=number)", "return dict(actor=actor,number=number,predicate_lemmas=({r['lemma'] for r in requested} if match and 'requested' in locals() and not any(r['lemma']=='robić' for r in requested) else set()))")
source=source.replace("any(not t.isalpha() for t in tokens)", "any(not (t.isalpha() or t.isdecimal()) for t in tokens)")
anchor="    if not compatible:return None"
source=source.replace(anchor,"    if requested.get('predicate_lemmas'):\n        compatible=[r for r in compatible if r['lemma'] in requested['predicate_lemmas']]\n"+anchor)
ast.parse(source)
(OUT/'native_source_commands_20261101.py').write_text(source,encoding='utf-8')
source=(ROOT/'source_clause_relations_20261101.py').read_text(encoding='utf-8')
anchor="    if not selected:return failure('actor_or_event_not_found')"
source=source.replace(anchor,"    if requested.get('predicate_lemmas'):\n        selected=[i for i in selected if set(states[i]['predicate_lemmas']) & requested['predicate_lemmas']]\n"+anchor)
ast.parse(source)
(OUT/'source_clause_relations_20261101.py').write_text(source,encoding='utf-8')
source=(ROOT/'grounded_sentence_worker_20261101.py').read_text(encoding='utf-8')
source=source.replace('import torch',"sys.path.insert(0,"+repr(str(ROOT))+")\nsys.path.insert(0,"+repr(str(OUT))+")\nimport torch",1)
(OUT/'grounded_sentence_worker.py').write_text(source,encoding='utf-8')
print(OUT)
