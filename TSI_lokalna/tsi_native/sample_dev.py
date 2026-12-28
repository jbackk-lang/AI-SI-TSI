from pathlib import Path
import sys,json,torch
from tokenizers import Tokenizer
W=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/native-source-dialogue-2026-10-20')));sys.path.insert(0,str(W));from native_generator import Generator
torch.set_num_threads(1);cp=torch.load(W/'artifacts/best.pt',weights_only=True,map_location='cpu');model=Generator(**cp['config']);model.load_state_dict(cp['weights']);model.eval();tok=Tokenizer.from_file(str(W/'tokenizer.json'));bos,user,assistant,eos=[tok.token_to_id(t) for t in ['[BOS]','[USER]','[ASSISTANT]','[EOS]']];rows=json.loads((W/'curriculum.json').read_text(encoding='utf-8'))['dev'];out=[]
for kind in ['free_dialogue','dialogue_grounded','source_definition','missing_source']:
 row=next(r for r in rows if r.get('kind')==kind);answer=tok.decode(model.generate([bos,user]+tok.encode(row['prompt']).ids+[assistant],eos,max_tokens=60));out.append({'kind':kind,'prompt':row['prompt'],'answer':answer,'expected':row['answer']})
Path('work/tsi-native-source/development-samples.json').write_text(json.dumps({'step':cp['step'],'outputs':out},ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'step':cp['step'],'outputs':out},ensure_ascii=False))
