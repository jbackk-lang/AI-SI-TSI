from pathlib import Path
import json,torch
from system import TSISystem
ROOT=Path(__file__).parent;torch.set_num_threads(1);out=ROOT.parents[1]/'outputs/TSI_ARGUMENTY_KONTROLA_KOSZT_DIAGNOZA.json'
if out.exists():raise RuntimeError('Already audited')
d=json.loads((ROOT.parents[1]/'outputs/TSI_ARGUMENTY_KONTROLA_RETENCJA_PARA.json').read_text(encoding='utf-8'));source,arm=list(d['arms'].values());rows=json.loads((ROOT/'artifacts/lexical_broad_validation_frozen.json').read_text(encoding='utf-8'));ids=[i for i,row in enumerate(rows) if (source['answers'][i]==row['gold'] and arm['answers'][i]!=row['gold']) or (not source['semantic_correct'][i] and arm['semantic_correct'][i])];selected=[rows[i] for i in ids];outputs=[]
for path in [ROOT/'artifacts/best/word_context_vocabulary_2100.pt',ROOT/'artifacts/binary_argument_repair/control/step_50.pt']:
 model=TSISystem(path);ps=model.language.interpret_batch([r['instruction'] for r in selected]);outputs.append([model.answer_parsed(r['facts'],p) for r,p in zip(selected,ps)])
cases=[]
for i,row,a,b in zip(ids,selected,*outputs):
 lost=source['answers'][i]==row['gold'] and arm['answers'][i]!=row['gold'];cases.append({'index':i,'row':row,'kind':'answer_loss_both_wrong_parse' if lost and not source['semantic_correct'][i] and not arm['semantic_correct'][i] else 'loss' if lost else 'semantic_gain','source':a,'candidate':b,'gold_state':row['gold']})
report={'scope':'READONLY exposed TEST verification; no modellearning/budgetchange or testnames training','cases':cases};out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print([(x['kind'],x['row']['operator'],x['source']['parsed'],x['candidate']['parsed']) for x in cases],flush=True)
