"""Read-only field-before-analysis experiment on the current shared weights."""
import json,types
from pathlib import Path
import torch
from torch.nn import functional as F
from tsi_clean_core import CleanTSI,BOS,EOS,SEP,PAD,encode
from tsi_learning_lineage import training_head
from tsi_stage_gate import foundation_cases
from tsi_signal_field import build_field
from tsi_lexical_wire import prepare_lexical_input

W=Path(__file__).resolve().parent;torch.set_num_threads(2)
parent,head=training_head(W);cp=torch.load(parent,map_location='cpu',weights_only=True)
model=CleanTSI(**cp['config']);model.load_state_dict(cp['weights']);model.eval()
assert not model.config.get('source_identity_skip'), 'Preserve the identity path explicitly if enabled'
original=model.encode_source
strength=0.
def encode_with_field(self,source):
    padding=source==PAD;h=self.embedding(source)
    if self.source_position is not None:h=h+self.source_position(torch.arange(source.shape[1],device=source.device))
    field,profiles=build_field(h,source,padding,strength)
    self.last_field_profiles=profiles
    return self.encoder(field,src_key_padding_mask=padding),padding

rows=[]
for word in ('kot','dom','pies','most','woda','noga'):
    prepared=prepare_lexical_input('Podaj słowo z wpisu.',[dict(id='test',word=word,form=word,pos='noun',source='controlled_audit')],1022,False)
    rows.append(dict(text=prepared['text'],answer=word))
source=torch.tensor([[BOS]+encode(r['text'])+[SEP] for r in rows[:2]])
prefix=torch.tensor([[BOS],[BOS]])
with torch.inference_mode():reference=model(source,prefix)
model.encode_source=types.MethodType(encode_with_field,model)
with torch.inference_mode():assert torch.equal(reference,model(source,prefix)), 'Zero field coupling must preserve the inherited result exactly'
results=[]
try:
    for strength in (0.,.1,.3):
        words=[]
        for row in rows:
            answer=model.generate_raw(row['text'],12,enrich_lexicon=False)
            words.append(dict(expected=row['answer'],**answer,exact=answer['text']==row['answer'] and answer['termination']=='model_eos'))
        logic=[]
        for question,expected in foundation_cases().items():
            answer=model.generate_raw(question,8,enrich_lexicon=False)
            logic.append(dict(expected=expected,**answer,exact=answer['text']==expected and answer['termination']=='model_eos'))
        row=dict(field_coupling=strength,word_exact=sum(r['exact'] for r in words),word_total=len(words),
                 logic_exact=sum(r['exact'] for r in logic),logic_total=len(logic),words=words)
        results.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
finally:model.encode_source=original
assert all(torch.equal(v,model.state_dict()[k]) for k,v in cp['weights'].items())
report=dict(checkpoint=head,zero_coupling_bit_identical=True,weights_changed=False,results=results,
            detector='initial heuristic; not trained or validated as a semantic classifier',
            scope='field before existing M/S/G/K analysis; no claim of full Chronoprocess/memory integration',
            production_changed=False)
(W/'AUDYT_POLE_PRZED_ANALIZA_TSI_20261028.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
