"""Diagnose refusal sources without training or changing application weights."""
from pathlib import Path
import hashlib,json,sys
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));R=W/'refusal-audit-20261025';R.mkdir(exist_ok=True)
sys.path.insert(0,str(APP));sys.path.insert(1,str(W))
from language_service import LanguageService
from meaning_solver import MeaningSolver,parse
from dataclasses import asdict
from linguistic_entity_context import ContextualMorphology
from conversation_frame_reader import ConversationFrameReader
solver=MeaningSolver(LanguageService(APP).morphology());reader=ConversationFrameReader(W/'language-foundation-20261024-v1/history-memory-2/reader.pt')
cases=[('supported','Kuba ma czerwony plecak.','Jaki kolor ma plecak Kuby?'),
 ('missing','','Jaki kolor ma plecak Kuby?'),
 ('wrong_person','Ewa ma czerwony plecak.','Jaki kolor ma plecak Kuby?'),
 ('conflict','Kuba ma czerwony plecak. Kuba ma niebieski plecak.','Jaki kolor ma plecak Kuby?')]
rows=[]
for name,source,question in cases:
 matrix=solver.analyze(source) if source else None;answer=solver.answer(source,question) if source else None
 query,reason=parse(question,question=True,morphology=ContextualMorphology(solver.morphology,(matrix or {}).get('entity_context',{})))
 row=dict(case=name,source=source,question=question,dialogue_reader=reader.read(question),matrix=matrix,semantic_answer=answer,
  parsed_question=asdict(query) if query else None,question_parse_failure=reason)
 rows.append(row);print(json.dumps(row,ensure_ascii=False,default=str),flush=True)
history=json.loads((W/'fact-binding-20261025-v1/history.json').read_text())
interrupted=dict(stopped=True,reason='Audit causes of refusal and unsupported generation before further training',
 last_update=history[-1],candidate_checkpoint_saved=(W/'fact-binding-20261025-v1/candidate.pt').exists(),production_weights_changed=False)
(W/'fact-binding-20261025-v1/interrupted.json').write_text(json.dumps(interrupted,indent=2),encoding='utf-8')
runtime_source=(W/'direct_decoder_runtime.py').read_text(encoding='utf-8')
findings=dict(training_interrupted=interrupted,
 deployed_readout_sha256=hashlib.sha256((APP/'artifacts/truth_readout/candidate.pt').read_bytes()).hexdigest(),
 generic_refusal_in_application='dialogue_service.DialogueService.unhandled: unsupported/missing_evidence dispatch',
 raw_generator_selection='Greedy token argmax; EOS or token/context limit; no learned evidence-sufficiency decision before generation',
 argmax_present='scores.argmax()' in runtime_source,reader_numeric_tags_only=['SET','OLD','NEW','DELTA'],cases=rows)
(R/'result.json').write_text(json.dumps(findings,ensure_ascii=False,default=str,indent=2),encoding='utf-8')
