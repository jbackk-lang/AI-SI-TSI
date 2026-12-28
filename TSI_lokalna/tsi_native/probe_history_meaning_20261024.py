"""Inspect the existing grammar matrices on history-dependent fact queries."""
import json
from pathlib import Path
from research_model_runtime import W
from meaning_solver import MeaningSolver
from language_service import LanguageService
app=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
solver=MeaningSolver(LanguageService(app).morphology())
cases=[('Ola ma niebieski plecak.','Jaki kolor ma plecak Oli?'),
       ('Ola ma czerwony plecak.','Co ma Ola?'),
       ('Mój klucz leży na biurku.','Gdzie leży mój klucz?')]
rows=[]
for text,question in cases:
 analysis=solver.analyze(text);answer=solver.answer(text,question)
 row=dict(source=text,question=question,analysis=analysis,answer=answer);rows.append(row)
 print(json.dumps(row,ensure_ascii=False),flush=True)
(W/'language-foundation-20261024-v1/history-dependent-1/meaning-probe.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2),encoding='utf-8')
