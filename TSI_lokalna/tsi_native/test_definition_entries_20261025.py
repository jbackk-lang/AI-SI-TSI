from pathlib import Path
import json
from definition_entry_spans import definition_entry_spans
from source_spans import SOURCE_PATTERN
W=Path(__file__).resolve().parent
def read(text):
 return [(text[a:b].casefold(),text[c:d].casefold()) for (a,b),(c,d) in definition_entry_spans(text)]
cases=[
 ('zamek: budowla',[('zamek','budowla')]),
 ('Opis: Glip to mechanizm. W tym opisie Zamek to budowla.',[('glip','mechanizm'),('zamek','budowla')]),
 ('Zamek to budowla. Opis: Glip to mechanizm.',[('zamek','budowla'),('glip','mechanizm')]),
 ('Zamek to budowla. Zamek to mechanizm.',[('zamek','budowla'),('zamek','mechanizm')]),
 ('Zamek to budowla. Zamek to budowla.',[('zamek','budowla'),('zamek','budowla')]),
 ('Brak danych.',[]),('Opis: Zamek to nie budowla.',[]),
 ('Nie zamek to budowla.',[]),
 ('In this source a bridge is a structure.',[('a bridge','a structure')]),
 ('Most wiszący oznacza rodzaj mostu.',[('most wiszący','rodzaj mostu')]),
]
for text,expected in cases:assert read(text)==expected,(text,read(text),expected)
rows=json.loads((W/'meaning-generalization-20261025-v2/data.json').read_text(encoding='utf-8'))
coverage={}
for split in ('train','dev','held'):
 passed=[]
 for row in rows[split]:
  found=[pair for m in SOURCE_PATTERN.finditer(row['prompt']) for pair in read(m[2])]
  expected=[tuple(v.casefold() for v in pair) for pair in row['relations']]
  assert found==expected,(row['prompt'],found,expected)
  passed.append(True)
 coverage[split]=len(passed)
report=dict(syntax_cases=len(cases),all_explicit_relations_preserved=coverage,answers_not_generated=True,production_changed=False)
(W/'definition-entry-verification-20261025.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
