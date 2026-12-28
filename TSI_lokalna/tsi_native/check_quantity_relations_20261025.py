from pathlib import Path
import json,sys
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));sys.path.extend([str(APP),str(APP/'modules')])
from language_service import LanguageService
from quantity_relation_matrix import QuantityRelationMatrix
matrix=QuantityRelationMatrix(LanguageService(APP).morphology());rows=[]
cases=[
 ('Trójkąt ma trzy boki.','Ile boków ma trójkąt?',3),
 ('Kwadrat ma cztery boki.','Ile boków ma kwadrat?',4),
 ('Pająk ma osiem nóg.','Ile nóg ma pająk?',8),
 # Morfeusz permits both koło and plural-only koła: retain ambiguity.
 ('Samochód ma 4 koła.','Ile kół ma samochód?',None),
 ('Samochód ma 4 drzwi.','Ile drzwi ma samochód?',4),
 ('Pudełko ma dwadzieścia trzy ściany.','Ile ścian ma pudełko?',23),
 ('Pudełko ma 6 ścian.','Ile ścian ma pudełko?',6),
 ('Trójkąt ma 3 boki.','Trójkąt ma ile boków?',3),
 ('Trójkąt ma 7 boków.','Ile boków ma trójkąt?',7),
 ('Trójkąt ma 3 boki. Kwadrat ma 4 boki.','Ile boków ma kwadrat?',4),
 ('Trójkąt ma 3 boki. Trójkąt ma trzy boki.','Ile boków ma trójkąt?',3),
 ('Trójkąt ma 3 boki. Trójkąt ma 4 boki.','Ile boków ma trójkąt?','conflict'),
 ('Trójkąt nie ma 3 boków.','Ile boków ma trójkąt?',None),
 ('Jeśli trójkąt ma 3 boki, to jest figurą.','Ile boków ma trójkąt?',None),
 ('Trójkąt ma 3 boki?','Ile boków ma trójkąt?',None),
 ('Trójkąt ma -3 boki.','Ile boków ma trójkąt?',None),
 ('Trójkąt ma 3,5 boku.','Ile boków ma trójkąt?',None),
 ('Kwadrat ma 4 boki.','Ile boków ma trójkąt?',None),
 ('Trójkąt ma 3 boki.','Ile nóg ma trójkąt?',None),
 ('Trójkąt ma 3 boki. Trójkąt nie ma 3 boków.','Ile boków ma trójkąt?',None),
 ('Trójkąt mają 3 boki.','Ile boków ma trójkąt?',None),
 ('Trójkąt ma jeden boki.','Ile boków ma trójkąt?',None),
 ('Pudełko ma 6 ściany.','Ile ścian ma pudełko?',None),
]
for text,question,expected in cases:
 reply=matrix.answer(text,question)
 actual=reply.get('relation',{}).get('value',reply.get('semantic_state')) if reply else None
 rows.append(dict(source=text,question=question,expected=expected,actual=actual,passed=actual==expected))
result=dict(passed=sum(r['passed'] for r in rows),total=len(rows),cases=rows)
R=W/'lesson-reader-20261025';(R/'quantity-checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(result,ensure_ascii=False));assert result['passed']==result['total']
