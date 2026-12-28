"""Real learned phrase generator; force initial search failure to test recovery."""
from pathlib import Path
import sys,json,torch
W=Path(__file__).resolve().parent;ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
sys.path.insert(0,str(ROOT));torch.set_num_threads(1)
from language_service import LanguageService
from polish_matrices import PolishMatrices
from meaning_solver import MeaningSolver
from sentence_composer import SentenceComposer
solver=MeaningSolver(PolishMatrices(ROOT,LanguageService(ROOT)))
composer=SentenceComposer(ROOT,solver);composer.load()
normal=composer.compose('Anna daje książkę Markowi.')
assert normal['status']=='generated' and normal['timdr_control']['active'],normal
original=composer.model.plans
calls=[]
def initially_empty(x,beam=3):
    calls.append(beam)
    return [] if beam==3 else original(x,beam=beam)
composer.model.plans=initially_empty
recovered=composer.compose('Anna nie daje książki Markowi.')
assert recovered['status']=='generated' and recovered['timdr_control']['beam_used']==6,recovered
assert calls==[3,6] and all(r['timdr_language']['verified'] for r in recovered['attempts'] if r['state']=='supported')
out=dict(normal=normal,recovered=recovered,beams=calls,initial_empty_beam_injected=True,weights_changed=False)
(W/'timdr-language-20261024-v1/phrase-search.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(real_neural_phrase_control=True,recovered_after_empty_initial_search=True,beams=calls)))
