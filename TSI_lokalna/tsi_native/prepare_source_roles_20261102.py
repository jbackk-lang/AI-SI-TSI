import ast, shutil
from pathlib import Path
ROOT=Path(__file__).parent
OUT=ROOT/'source-roles-20261102'
OUT.mkdir(exist_ok=True)
source=(ROOT/'native_source_commands_20261101.py').read_text(encoding='utf-8')
anchor="    actor=requested['actor'];number=requested['number']\n    text=context.strip()"
replacement="""    actor=requested['actor'];number=requested['number']
    from english_source_roles_20261102 import reading as english_reading
    english=english_reading(context,actor)
    if english is not None:return english
    text=context.strip()"""
assert source.count(anchor)==1;source=source.replace(anchor,replacement)
anchor="    subjects=[r for r in subjects if not any(a['lexeme']==r['lexeme'] and a['features'].get('case')=='acc'\n        and a['features'].get('number')==r['features'].get('number') for a in analyses[actor_position])]"
replacement="""    candidates=subjects
    subjects=[r for r in candidates if not any(a['lexeme']==r['lexeme'] and a['features'].get('case')=='acc'
        and a['features'].get('number')==r['features'].get('number') for a in analyses[actor_position])]
    # A syncretic noun can still be the only possible explicit subject:
    # "pada deszcz", "wiatr wieje". With two possible nouns keep abstaining.
    nominative_positions={i for i,rows in enumerate(analyses) if any(r['features'].get('pos')=='subst' and r['features'].get('case')=='nom' for r in rows)}
    lexical_verbs={r['lemma'] for rows in analyses for r in rows if r['features'].get('pos')=='fin'}
    if not subjects and nominative_positions=={actor_position} and lexical_verbs and lexical_verbs <= {'padać','wiać'}:subjects=candidates"""
assert source.count(anchor)==1;source=source.replace(anchor,replacement)
ast.parse(source);(OUT/'native_source_commands_20261101.py').write_text(source,encoding='utf-8')
source=(ROOT/'source_clause_relations_20261101.py').read_text(encoding='utf-8')
source=source.replace("and t!='nie']","and t.casefold() not in ('nie','not')]")
source=source.replace("    tokens=re.findall(r'\\w+',reading['text'])\n    predicate=", "    if reading.get('language')=='en':return reading['text'].strip().rstrip('.')\n    tokens=re.findall(r'\\w+',reading['text'])\n    predicate=")
anchor="    return candidates[0] if len(candidates)==1 else None"
replacement="""    if len(candidates)==1:return candidates[0]
    if candidates:return None
    from english_source_roles_20261102 import reading as english_reading
    return english_reading(clause)"""
assert source.count(anchor)==1;source=source.replace(anchor,replacement)
anchor="        parts=LINK.split(text);clauses=parts[::2];connectors=[v.casefold() for v in parts[1::2]]"
replacement="""        from english_source_roles_20261102 import reading as english_reading
        # English article 'a' is not the Polish conjunction 'a'.
        parts=[text] if english_reading(text) is not None else LINK.split(text)
        clauses=parts[::2];connectors=[v.casefold() for v in parts[1::2]]"""
assert source.count(anchor)==1;source=source.replace(anchor,replacement)
ast.parse(source);(OUT/'source_clause_relations_20261101.py').write_text(source,encoding='utf-8')
source=(ROOT/'english_source_roles_20261102.py').read_text(encoding='utf-8').replace("Path(__file__).parent/'data/native_lexical_sources.json'",repr(str(ROOT/'data/native_lexical_sources.json')))
# Keep candidate configuration explicit without copying the 23 MB dictionary.
source=source.replace("("+repr(str(ROOT/'data/native_lexical_sources.json'))+").read_text", "Path("+repr(str(ROOT/'data/native_lexical_sources.json'))+").read_text")
ast.parse(source);(OUT/'english_source_roles_20261102.py').write_text(source,encoding='utf-8')
source=(ROOT/'grounded_sentence_worker_20261101.py').read_text(encoding='utf-8')
source=source.replace('import torch',"sys.path.insert(0,"+repr(str(ROOT))+")\nsys.path.insert(0,"+repr(str(OUT))+")\nimport torch",1)
(OUT/'grounded_sentence_worker.py').write_text(source,encoding='utf-8')
print(OUT)
