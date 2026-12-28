"""Question/field intervention audit; verified source records, no learning."""
import json
from pathlib import Path
import torch
from tsi_clean_core import CleanTSI,BOS,EOS,SEP,encode,decode
from tsi_learning_lineage import training_head

W=Path(__file__).resolve().parent
torch.set_num_threads(2)
parent,head=training_head(W)
cp=torch.load(parent,map_location='cpu',weights_only=True)
model=CleanTSI(**cp['config']);model.load_state_dict(cp['weights']);model.eval()
data=json.loads((W/'data/two_teachers_20261028.json').read_text(encoding='utf-8'))
records=[r for r in data['train']+data['dev'] if r['task']=='lemma']
outputs=[];first_distributions={};memories={}
with torch.inference_mode():
    for ri,row in enumerate(records):
        form,lemma=row['reference']['forma'],row['reference']['lemat']
        for order in ([0,1] if ri<3 else [0]):
            fields=[f'FORMA {form}',f'LEMAT {lemma}']
            if order:fields.reverse()
            for field in (['LEMAT','FORMA'] if ri<3 else ['LEMAT']):
                text='JEZYK\n'+'\n'.join(fields)+'\nPODAJ '+field
                expected=lemma if field=='LEMAT' else form
                source=torch.tensor([[BOS]+model.source_tokens(text,enrich_lexicon=False)+[SEP]])
                memory,padding=model.encode_source(source)
                prefix=torch.tensor([[BOS]])
                distribution=model.decode_prefix(prefix,memory,padding)[0,-1].softmax(-1)
                key=(ri,order,field)
                first_distributions[key]=distribution
                memories[key]=memory[0,~padding[0]].mean(0)
                tokens=[];termination='token_budget'
                for _ in range(12):
                    value=int(model.decode_prefix(prefix,memory,padding)[0,-1].argmax())
                    if value==EOS:termination='model_eos';break
                    if value in (0,BOS,SEP):termination='invalid_control_token';break
                    tokens.append(value);prefix=torch.cat((prefix,torch.tensor([[value]])),1)
                gold=encode(expected)+[EOS]
                logits=model.decode_prefix(torch.tensor([[BOS]+gold[:-1]]),memory,padding)[0]
                ranks=(logits>logits.gather(-1,torch.tensor(gold)[:,None])).sum(-1)+1
                prediction=decode(tokens)
                output=dict(form=form,lemma=lemma,field=field,order=order,input=text,
                            expected=expected,text=prediction,termination=termination,
                            exact=prediction==expected and termination=='model_eos',
                            gold_prefix_predictions=decode(logits.argmax(-1).tolist()),
                            gold_ranks=ranks.tolist(),gold_token_ids=gold,
                            predicted_token_ids=logits.argmax(-1).tolist())
                outputs.append(output)
                print(json.dumps(dict(form=form,field=field,order=order,expected=expected,text=prediction),ensure_ascii=False),flush=True)
    contrasts=[]
    for ri in range(3):
        for order in (0,1):
            a,b=(ri,order,'LEMAT'),(ri,order,'FORMA')
            contrasts.append(dict(kind='question_changed_same_record',record=ri,order=order,
                                  first_token_total_variation=float((first_distributions[a]-first_distributions[b]).abs().sum()/2),
                                  mean_memory_relative_change=float((memories[a]-memories[b]).norm()/memories[a].norm())))
report=dict(checkpoint=head,outputs=outputs,exact=sum(r['exact'] for r in outputs),total=len(outputs),
            contrasts=contrasts,source='existing verified Morfeusz/SGJP records',weights_changed=False,
            note='Changed question/field order cases are diagnostics, not previously mastered skills.')
path=W/'AUDYT_POL_ZRODLA_TSI_20261028.json'
path.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dict(report=path.name,exact=report['exact'],total=report['total']),ensure_ascii=False),flush=True)
