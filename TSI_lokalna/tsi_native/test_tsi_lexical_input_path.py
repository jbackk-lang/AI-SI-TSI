import json
from pathlib import Path
import torch
from tsi_clean_core import CleanTSI,BOS,SEP,encode,decode
torch.set_num_threads(1)
m=CleanTSI(width=32,heads=4,encoder_layers=1,decoder_layers=1,timdr_encoder=True,logic_layout=True,lexical_context=True)
tokens=m.source_tokens('Kot biegnie.')
prepared=decode(tokens)
assert 'SLOWNIK' in prepared and 'FORMA' in prepared
assert any(r['lemma']=='kot' for r in m.last_lexical_evidence['evidence'])
assert any(r['lemma']=='biec' for r in m.last_lexical_evidence['evidence'])
assert not m.last_lexical_evidence['task_answer_generated']
source=torch.tensor([[BOS]+tokens+[SEP]])
prefix=torch.tensor([[BOS]+encode('kot')])
logits=m(source,prefix);logits.square().mean().backward()
assert m.encoder.layers[0].self_attn.value.weight.grad.abs().sum()>0
assert m.decoder.layers[0].self_attn.in_proj_weight.grad.abs().sum()>0
assert m.source_tokens('LOGIC\tbinary\tNOT\tT')==encode('LOGIC binary NOT T')
assert m.last_lexical_evidence is None
report=dict(lexical_input_reaches_encoder=True,morphological_features_reach_encoder=True,
    encoder_and_decoder_gradients=True,formal_logic_input_preserved=True,
    inference_answers_not_supplied_by_dictionary=True,weights_trained_in_this_check=False,
    lexical_understanding_not_yet_qualified=True)
Path('SPRAWDZIAN_WEJSCIA_SLOWNIKA_20261027.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report))
