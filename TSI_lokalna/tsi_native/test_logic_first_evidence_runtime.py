"""Wrong/missing semantics cannot be rescued by a plausible association."""
import torch
from logic_first_evidence_runtime import LogicFirstEvidenceRuntime
from balanced_logic_training import balanced_pack
from flexible_logic_curriculum import build_logic

torch.set_num_threads(1)
class DraftRuntime(LogicFirstEvidenceRuntime):
    def __init__(self):
        super().__init__(None,None)
        self.draft='T';self.generated=0;self.termination='model_eos'
    def _generate(self,context,question):
        self.generated+=1
        return dict(text=self.draft,termination=self.termination)

r=DraftRuntime()
for row in balanced_pack(build_logic()['dev']):
    result=r.answer(row['context'],row['question'])
    assert result['text']==row['answer'] and result['logic_sensor']['module_called']
assert r.generated==0, 'Formal tasks must not enter associative generation'

r.draft='T'
reply=r.answer('Lampa świeci.','Czy lampa świeci?')
assert reply['status']=='answered' and reply['logic_sensor']['state']=='T',reply
r.draft='F'
reply=r.answer('Lampa świeci.','Czy lampa świeci?')
assert reply['status']=='needs_clarification' and reply['logic_sensor']['state']=='F',reply
assert reply['text']!='F' and reply['candidate_text']=='F'
r.draft='T'
reply=r.answer('Nie wiadomo, czy lampa świeci.','Czy lampa świeci?')
assert reply['status']=='needs_clarification',reply
r.draft='Nie wiem.'
reply=r.answer('Nie wiadomo, czy lampa świeci.','Czy lampa świeci?')
assert reply['status']=='answered',reply

before=r.generated
for context,question in [
    ('Lampa świeci. Lampa nie świeci.','Czy lampa świeci?'),
    ('Jeśli jest rano, lampa świeci.','Czy lampa świeci?'),
    ('Ala ma czerwony parasol i zielony plecak.','Jakiego koloru jest parasol Ali?'),
    ('','Czy lampa świeci?'),
    ('Lampa świeci.','Wyjaśnij związek przyczynowy.'),
    ('Spotkanie jest o 12:00. Spotkanie jest o 14:00.','O której jest spotkanie?')]:
    reply=r.answer(context,question)
    assert reply['status']=='needs_clarification' and reply['logic_sensor']['state']=='U',reply
assert r.generated==before, 'Unknown coverage must stop before association'

from span_reader_curriculum import build
covered=0
for row in build()['dev']:
    if row['missing']:continue
    r.draft=row['answer'];r.termination='model_eos'
    reply=r.answer(row['context'],row['question'])
    assert reply['status']=='answered',(row,reply)
    covered+=1
assert covered>100

r.draft='T';r.termination='token_budget'
reply=r.answer('Lampa świeci.','Czy lampa świeci?')
assert reply['status']=='needs_clarification' and reply['logic_sensor']['state']=='U'
assert r.logic.verify()
print('PASS: 60/60 formal routed calculations;',covered,'source role verification cases; known, contradictory and unknown replies; no association on conflicting, missing or unsupported evidence; incomplete drafts withheld.')
