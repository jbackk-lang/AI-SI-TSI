import torch
from tsi_clean_core import CleanTSI,encode
torch.set_num_threads(1)
m=CleanTSI(width=32,heads=4,encoder_layers=1,decoder_layers=1,logic_layout=True)
for fields in [('LOGIC','binary','NOT','T'),('LOGIC','ternary','AND','U','F')]:
    expected=encode(' '.join(fields))
    for sep in (' ','   ','\t','\n',' \t '):assert m.source_tokens(sep.join(fields))==expected
assert m.source_tokens('LOGIC binary AND T F')!=m.source_tokens('LOGIC binary OR T F')
assert m.source_tokens('LOGIC binary NOT T')!=m.source_tokens('LOGIC binary NOT F')
for text in ('a  paragraph\nwith meaning','SETS {"x":"a  b"}','CALC 2 + 3'):
    assert m.source_tokens(text)==encode(text)
plain=CleanTSI(width=32,heads=4,encoder_layers=1,decoder_layers=1)
assert plain.source_tokens('LOGIC\tbinary\tNOT\tT')==encode('LOGIC\tbinary\tNOT\tT')
print('PASS: optional formal input layout preserves operator/operands, unifies only whitespace, leaves prose and old models unchanged.')
