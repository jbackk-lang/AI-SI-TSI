"""Counterfactual replies inspected independently of the training batches."""
import json
from pathlib import Path
import torch
from evidence_generator import load_evidence_generator,answer_source
W=Path(__file__).resolve().parent;R=W/'evidence-generator-20261026-v1'
torch.set_num_threads(1)
model,tok=load_evidence_generator(R/'candidate.pt')
cases=[
 ('Ewa ma zielony plecak. Adam ma czerwony plecak.','Jakiego koloru jest plecak Ewy?','zielony'),
 ('Ewa ma czerwony plecak. Adam ma zielony plecak.','Jakiego koloru jest plecak Ewy?','czerwony'),
 ('Zielony plecak ma Ewa. Czerwony plecak ma Adam.','Jakiego koloru jest plecak Ewy?','Zielony'),
 ('Ewa ma plecak. Adam ma czerwony plecak.','Jakiego koloru jest plecak Ewy?','Nie ma tej informacji w tekście.'),
 ('Ewa ma fioletowy kask. Adam ma czarny kask.','Jakiego koloru jest kask Ewy?','fioletowy'),
 ('Spotkanie Ewy jest o 14:30. Spotkanie Adama jest o 09:15.','O której jest spotkanie Ewy?','14:30'),
 ('Spotkanie Ewy było o 14:30. Nowa godzina spotkania Ewy to 16:45.','Jaka jest nowa godzina spotkania Ewy?','16:45'),
 ('Ewa jedzie jutro do Gdańska. Adam jedzie pojutrze do Krakowa.','Dokąd jedzie Ewa?','Gdańska'),
]
out=[]
for context,question,expected in cases:
    reply=answer_source(model,tok,context,question,max_tokens=64)
    out.append(dict(context=context,question=question,expected=expected,**reply,correct=reply['text'].casefold()==expected.casefold() and reply['termination']=='model_eos'))
(R/'counterfactual-replies.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
for row in out:print(json.dumps(row,ensure_ascii=False),flush=True)
