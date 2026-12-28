"""Verify the real dictionary -> serializer -> model-byte-input connection."""
import json
from pathlib import Path
import torch
from tsi_clean_core import CleanTSI,decode
from tsi_learning_lineage import training_head
from tsi_stage_gate import foundation_cases
from tsi_lexical_wire import PROTOCOL

W=Path(__file__).resolve().parent;torch.set_num_threads(2)
parent,head=training_head(W);cp=torch.load(parent,map_location='cpu',weights_only=True)
model=CleanTSI(**cp['config']);model.load_state_dict(cp['weights']);model.eval()
checks=[]
for word in ('kot','dom','liczba','odejmować','dwa','pięć'):
    question='Podaj słowo z wpisu.'
    request=dict(kind='lookup',word=word,view='word',limit=1)
    prepared=model.lexical_memory.prepare(question,max_bytes=1022,request=request)
    tokens=model.source_tokens(question,lexical_request=request)
    assert decode(tokens)==prepared['text']
    assert prepared['protocol']==PROTOCOL and prepared['included_records']
    assert len(tokens)+2<=model.config['max_context']
    wire=json.loads(prepared['text'].splitlines()[3])
    assert wire['slowo']==prepared['included_records'][0]['word']
    checks.append(dict(requested_word=word,delivered_word=wire['slowo'],byte_exact=True,
                       source_bytes=len(tokens),records=len(prepared['included_records']),
                       model_received_protocol=model.last_lexical_evidence['protocol']))
logic=[]
for question,expected in foundation_cases().items():
    answer=model.generate_raw(question,8,enrich_lexicon=False)
    logic.append(dict(input=question,expected=expected,**answer,
                      exact=answer['text']==expected and answer['termination']=='model_eos'))
result=dict(checkpoint=head,dictionary_input_checks=checks,
            raw_logic_exact=sum(r['exact'] for r in logic),raw_logic_total=len(logic),
            logic_outputs=logic,weights_changed=False,
            reading_understanding_proven=False,live_protocol=PROTOCOL)
(W/'AUDYT_POLACZENIA_SLOWNIKA_TSI_20261028.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(dictionary_input_checks=len(checks),byte_exact=True,raw_logic_exact=result['raw_logic_exact'],
                     raw_logic_total=len(logic),reading_understanding_proven=False)),flush=True)
