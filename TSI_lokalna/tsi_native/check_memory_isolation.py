from pathlib import Path
import ast, concurrent.futures, json,re,sys,torch
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
torch.set_num_threads(1)
cp=torch.load(W/'full-text-v1/model.pt',weights_only=True)
model=restore_full_text(cp);tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_joint.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='encode'],type_ignores=[]),'packer','exec'))
rows=[]
for name,obj in [('Anna','klucz'),('Dorota','parasol'),('Robert','bilet'),('Lucyna','telefon')]:
    r={'prompt':f'Źródło [S1]: {name} ma {obj}.\nPytanie: Co ma {name}?','answer':f'{name} ma {obj}. [S1]','kind':'dialogue_grounded','expected_source':'S1'}
    p=encode(r);rows.append((torch.tensor([p[0][:p[2]]]),torch.tensor([p[2]]),torch.tensor([p[3][:p[2]]])))
@torch.inference_mode()
def run(i):
    output,selection=model(*rows[i])
    return output[0,-1].clone(),selection.clone()
reference=[run(i) for i in range(4)]
before=run(0);run(1);after=run(0)
checks={'A_B_A_exact':all(torch.equal(x,y) for x,y in zip(before,after)),'different_text_changes_output':not torch.equal(reference[0][0],reference[1][0])}
model._prompt_memory_cache.clear();model._lexical_cache.clear()
indices=[0,1,2,3,3,2,1,0]
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
    results=list(pool.map(run,indices))
checks['parallel_requests_match_serial']=all(all(torch.equal(a,b) for a,b in zip(result,reference[index])) for result,index in zip(results,indices))
report={'checks':checks,'requests':len(indices),'workers':2,'shared_hidden_hook_removed':True,'scope':'Inference isolation. Does not establish semantic answer quality.'}
(W/'full-text-v1/memory-isolation-checks.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
print(json.dumps(report),flush=True)
assert all(checks.values())
