"""One additional generation pass; no answer-key feedback to the model."""
from pathlib import Path
import ast,json,re,sys,torch
from torch.nn import functional as F
W=Path(__file__).resolve().parent;OUT=W/'source-balance-v1'
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
torch.set_num_threads(1)
cp=torch.load(OUT/'model.pt',weights_only=True);model=restore_full_text(cp);tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_full_text.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('encode','generate')],type_ignores=[]),'functions','exec'))
previous=json.loads((OUT/'report.json').read_text(encoding='utf-8'))
drafts=[r for r in previous['candidate_outputs'] if r['kind']=='dialogue_grounded']
rows=[]
for row in drafts:
    prompt=row['prompt']+'\nSzkic odpowiedzi do sprawdzenia (może zawierać błąd): '+row['generated'].strip()+'\nSprawdź treść oraz oznaczenie źródła. Podaj wyłącznie poprawioną odpowiedź.'
    correction={**row,'prompt':prompt}
    try:packed=encode(correction)
    except ValueError:
        rows.append({'draft':row,'skipped':'Explicit context overflow'});continue
    result=generate([(correction,packed)])[0]
    rows.append({'draft':row,'second_pass':result,'improved':not row['exact'] and result['exact'],'regressed':row['exact'] and not result['exact']})
    print(json.dumps({'first':row['generated'],'second':result['generated'],'improved':rows[-1]['improved'],'regressed':rows[-1]['regressed']},ensure_ascii=False),flush=True)
report={'scope':'Single correction pass using own draft and original sources. No gold answer, expected-source label or evaluator result in prompt. Frozen generator weights. Small development diagnostic.','outputs':rows,'first_exact':sum(r['exact'] for r in drafts),'second_exact':sum(r.get('second_pass',{}).get('exact',False) for r in rows),'n':len(rows),'deployed':False}
(OUT/'self-correction-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
