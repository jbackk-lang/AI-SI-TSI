"""Real Polish morphology; whole compounds, negation, links and regression."""
from pathlib import Path
import sys,json,importlib.util,torch
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));R=W/'compound-reader-20261024-v1'
sys.path.append(str(APP));torch.set_num_threads(1)
from language_service import LanguageService
from polish_matrices import PolishMatrices
from linguistic_entity_context import ContextualMorphology
import case_frame_parser as previous_parser
import meaning_solver as previous_meaning
from timdr_language import assess
from timdr_language_observers import from_meaning_analysis
morph=PolishMatrices(APP,LanguageService(APP))

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module);return module
parser=load('_compound_candidate_parser',R/'case_frame_parser.py');parser.rules=previous_parser.rules
sys.modules['case_frame_parser']=parser
meaning=load('_compound_candidate_meaning',R/'meaning_solver.py');sys.modules['meaning_solver']=meaning
solver=meaning.MeaningSolver(morph)
composer_module=load('_compound_candidate_composer',R/'sentence_composer.py')
composer=composer_module.SentenceComposer(APP,solver)
cases=[
 ('Anna daje książkę Markowi i Ewa daje klucz Piotrowi.',2,['conjunction']),
 ('Anna daje książkę Markowi oraz Ewa daje klucz Piotrowi.',2,['conjunction']),
 ('Anna daje książkę Markowi, ale Ewa nie daje klucza Piotrowi.',2,['contrast']),
 ('Anna daje książkę Markowi, a Ewa daje klucz Piotrowi.',2,['conjunction']),
 ('Anna daje książkę Markowi, bo Ewa daje klucz Piotrowi.',2,['cause']),
 ('Anna daje książkę Markowi, ponieważ Ewa daje klucz Piotrowi.',2,['cause']),
 ('Anna daje książkę Markowi, więc Ewa daje klucz Piotrowi.',2,['cause']),
 ('Anna nie daje książki Markowi i Ewa nie daje klucza Piotrowi.',2,['conjunction']),
 ('Anna daje książkę Markowi i Ewa daje klucz Piotrowi, ale Maria czyta książkę.',3,['conjunction','contrast']),
 ('Anna daje książkę Markowi. Ewa daje klucz Piotrowi.',2,[]),
 ('Anna daje książkę Markowi, ale coś niezrozumiałego.',0,None),
 ('Anna daje książkę Markowi lub Ewa daje klucz Piotrowi.',0,None),
 ('Anna daje książkę Markowi i czyta książkę.',0,None),
 ('Anna daje książkę Markowi, która czyta książkę.',0,None),
 ('Anna daje książkę Markowi i Ewa daje klucz Piotrowi oraz Maria czyta książkę i Ola kupuje książkę.',4,['conjunction','conjunction','conjunction']),
]
rows=[]
for text,count,kinds in cases:
    result=solver.analyze(text)
    correct=(len(result['frames'])==count and (not result['complete'] if kinds is None else result['complete'] and [r['kind'] for r in result['relations']]==kinds))
    rows.append(dict(text=text,expected_frames=count,actual=result,correct=correct))
old=json.loads((W/'reader-mood-disambiguation-20261024-v1/results.json').read_text(encoding='utf-8'))
regression=[]
for r in old['rows']:
    row,why=parser.parse_cases(r['text'],r['question'],meaning.fold,ContextualMorphology(morph,old['source_scoped_entity_context']))
    regression.append(dict(text=r['text'],correct=row==r['after'] and why==r['after_reason']))
prior=json.loads((W/'reader-mood-disambiguation-20261024-v1/context-cases.json').read_text(encoding='utf-8'))
audits=[]
for r in prior:
    audit=solver.audit(r['source'],r['candidate'])
    report=assess(from_meaning_analysis(audit['source_matrix']),r['candidate'],dict(frames=audit['candidate_matrix']['frames'],complete=audit['candidate_matrix']['complete']))
    audits.append(dict(**r,correct=report['state']==r['expected'],actual=report['state']))
source='Anna daje książkę Markowi, bo Ewa daje klucz Piotrowi.'
same=solver.audit(source,source)
reversed_cause=solver.audit(source,'Anna daje książkę Markowi, więc Ewa daje klucz Piotrowi.')
checklinks=dict(same_supported=same['state']=='supported',reversed_cause_rejected=reversed_cause['state']=='rejected')
from timdr_language_observers import meaning_observer
context=from_meaning_analysis(same['source_matrix']);observe=meaning_observer(solver)
checklinks['timdr_reversed_cause_F']=assess(context,'test',observe('Anna daje książkę Markowi, więc Ewa daje klucz Piotrowi.',context))['state']=='F'
checklinks['timdr_same_cause_T']=assess(context,source,observe(source,context))['state']=='T'
generated=[]
for text in [cases[i][0] for i in (0,2,4,9)]:
    result=composer.compose(text);generated.append(dict(text=text,result=result,correct=result.get('status')=='generated'))
result=dict(compounds=dict(correct=sum(r['correct'] for r in rows),total=len(rows),rows=rows),
    atomic_regression=dict(correct=sum(r['correct'] for r in regression),total=len(regression),rows=regression),
    semantic_regression=dict(correct=sum(r['correct'] for r in audits),total=len(audits),rows=audits),
    link_controls=checklinks,multi_clause_generation=dict(correct=sum(r['correct'] for r in generated),total=len(generated),rows=generated),weights_changed=False)
(R/'report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:{kk:vv for kk,vv in v.items() if kk!='rows'} if isinstance(v,dict) else v for k,v in result.items()},ensure_ascii=False),flush=True)
assert result['compounds']['correct']==len(rows),[r['text'] for r in rows if not r['correct']]
assert all(r['correct'] for r in regression) and all(r['correct'] for r in audits)
assert all(checklinks.values())
assert all(r['correct'] for r in generated),[r['result'] for r in generated if not r['correct']]
