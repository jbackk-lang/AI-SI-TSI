"""Separate lexical budget omissions from encoder-branch interference."""
import json
from pathlib import Path
import torch
from torch.nn import functional as F
from tsi_clean_core import CleanTSI,BOS,EOS,SEP,PAD,encode
from tsi_learning_lineage import training_head
from tsi_lexical_wire import prepare_lexical_input
from tsi_stage_gate import foundation_cases
W=Path(__file__).resolve().parent;torch.set_num_threads(2)
parent,head=training_head(W);cp=torch.load(parent,map_location='cpu',weights_only=True)
model=CleanTSI(**cp['config']);model.load_state_dict(cp['weights']);model.eval()
budget=[]
for word in ('kot','dom','liczba','odejmować','dwa','pięć'):
    question='Wyjaśnij znaczenie słowa '+word+'.'
    request=dict(kind='lookup',word=word,view='meaning',limit=1)
    for size in (model.config.get('lexical_context_bytes',1022),1022):
        p=model.lexical_memory.prepare(question,max_bytes=size,request=request)
        lines=[json.loads(line) for line in p['text'].splitlines()[3:]]
        budget.append(dict(word=word,budget=size,input_bytes=len(p['text'].encode()),
                           complete_definitions=sum(bool(r.get('znaczenia')) for r in lines),
                           omitted_fields=p['omitted_fields'],omitted_records=p['omitted_record_ids']))
        print(json.dumps(budget[-1],ensure_ascii=False),flush=True)

examples=[]
for word in ('kot','dom','pies','most','woda','noga'):
    p=prepare_lexical_input('Podaj słowo z wpisu.',[dict(id='test',word=word,form=word,pos='noun',source='controlled_audit',glosses=[])],1022,False)
    examples.append(dict(text=p['text'],answer=word))
def pack(rows):
    ss=[[BOS]+encode(r['text'])+[SEP] for r in rows];aa=[encode(r['answer'])+[EOS] for r in rows]
    s=torch.full((len(ss),max(map(len,ss))),PAD,dtype=torch.long)
    p=torch.full((len(aa),max(map(len,aa))),PAD,dtype=torch.long);t=torch.full_like(p,-100)
    for i,(x,y) in enumerate(zip(ss,aa)):
        s[i,:len(x)]=torch.tensor(x);p[i,:len(y)]=torch.tensor([BOS]+y[:-1]);t[i,:len(y)]=torch.tensor(y)
    return s,p,t
s,p,t=pack(examples);contrasts=[]
for branch in (None,'signal','geometry','modal','chrono'):
    model.encoder.ablate=branch
    with torch.inference_mode():
        logits=model(s,p)
        loss=float(F.cross_entropy(logits.transpose(1,2),t,ignore_index=-100))
    answers=[]
    for r in examples:
        answer=model.generate_raw(r['text'],12,enrich_lexicon=False)
        answers.append(dict(expected=r['answer'],**answer,exact=answer['text']==r['answer'] and answer['termination']=='model_eos'))
    logic=[]
    for question,expected in foundation_cases().items():
        answer=model.generate_raw(question,8,enrich_lexicon=False)
        logic.append(answer['text']==expected and answer['termination']=='model_eos')
    row=dict(disabled_branch=branch,word_loss=loss,word_exact=sum(r['exact'] for r in answers),word_total=len(answers),
             logic_exact=sum(logic),logic_total=len(logic),answers=answers)
    contrasts.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
model.encoder.ablate=None
result=dict(checkpoint=head,budget_checks=budget,branch_checks=contrasts,
            source_identity_skip=model.config.get('source_identity_skip',False),
            minimum_stream_attention_weight=.1,weights_changed=False)
(W/'AUDYT_PRZEPLYWU_SLOWNIKA_TSI_20261028.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
