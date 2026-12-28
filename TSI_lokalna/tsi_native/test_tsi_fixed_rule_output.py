"""Public output must follow fixed rules even with a deliberately wrong generator."""
import json
from pathlib import Path
import torch
from tsi_clean_core import CleanTSI
from tsi_clean_curriculum import binary_truth
from logical_rehearsal_cases import gate

torch.set_num_threads(1)
model=CleanTSI(width=32,heads=4,encoder_layers=1,decoder_layers=1)
cases=[]
for mode,values in [('binary','TF'),('ternary','TFU')]:
    for op in ('BUF','NOT','AND','OR','NAND','NOR','XOR','XNOR','IMPLIES','EQUIV'):
        for a in values:
            for b in ([None] if op in ('BUF','NOT') else values):
                text=f'LOGIC {mode} {op} {a}'+(' '+b if b else '')
                expected=binary_truth(op,a,b) if mode=='binary' else gate(op,a,b)
                cases.append((text,expected))
cases.extend([('CALC 0.1+0.2','3/10'),('a ∈ {a,b}','T'),('a ∈ ∅','F'),('a ∈ ?','U')])
# The arithmetic API supplies a display string as well as the exact fraction.
for text,expected in cases:
    wrong='F' if expected!='F' else 'T'
    model.generate_raw=lambda *args,**kwargs:dict(text=wrong,termination='model_eos')
    reply=model.generate(text)
    assert reply['text']==expected,(text,reply)
    assert reply['correction_applied'] and reply['verification_status']=='corrected_by_rule'
    assert reply['neural_candidate']['text']==wrong
    assert reply['rule_checked'] and reply['result_source']=='fixed_rule'

model.generate_raw=lambda *args,**kwargs:dict(text='F',termination='model_eos')
reply=model.generate('LOGIC binary NOT T')
assert reply['verification_status']=='agreed' and not reply['correction_applied']
model.generate_raw=lambda *args,**kwargs:dict(text='F',termination='token_budget')
assert model.generate('LOGIC binary NOT T')['correction_applied']

def must_not_generate(*args,**kwargs):
    raise AssertionError('Incomplete or unsupported request must not be guessed')
model.generate_raw=must_not_generate
for text in ('LOGIC binary AND T','LOGIC binary NOT U','LOGIC ternary BUF TF','SETS {}','unrecognized request'):
    reply=model.generate(text)
    assert reply['status']=='needs_clarification' and reply['text']==''
    assert reply['neural_candidate'] is None

with torch.no_grad():model.rules.truth_tables[0,0,0]=0
try:
    model.generate('LOGIC binary NOT T')
    raise AssertionError('Corrupted table accepted')
except RuntimeError as error:
    assert 'Protected truth table changed' in str(error)
Path('SPRAWDZIAN_STALEJ_KONTROLI_20261027.json').write_text(json.dumps(dict(
    formal_cases=len(cases),corrected_wrong_candidates=len(cases),
    agreement_checked=True,incomplete_generation_checked=True,
    incomplete_requests_abstain=True,damaged_table_blocks_output=True,
    neural_accuracy_claimed=False,production_applications_changed=False),indent=2),encoding='utf-8')
print(f'PASS: {len(cases)} fixed-rule results resist wrong candidates; agreement, incomplete generation, clarification and damaged-table checks passed.')
