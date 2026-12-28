from pathlib import Path
import sys,json,torch
from tokenizers import Tokenizer
W=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/native-source-dialogue-2026-10-20')));sys.path.insert(0,str(W/'source-copy-v3'))
from native_generator import Generator
from copy_head_shift import CopyHead
from torch.nn import functional as F
torch.set_num_threads(2)
cp=torch.load(W/'artifacts/candidate.pt',weights_only=True);base=Generator(**cp['config']);base.load_state_dict(cp['weights']);base.eval();head=CopyHead(cp['config']['width']);head.load_state_dict(torch.load(W/'source-copy-v3/copy-artifacts/head.pt',weights_only=True)['weights']);head.eval()
tok=Tokenizer.from_file(str(W/'tokenizer.json'));bos,user,assistant,eos=[tok.token_to_id(x) for x in ['[BOS]','[USER]','[ASSISTANT]','[EOS]']];cap={};base.norm.register_forward_hook(lambda m,a,h:cap.update(h=h))
data=json.loads((W/'curriculum.json').read_text(encoding='utf-8'));outputs=[]
@torch.inference_mode()
def evaluate(row):
 prefix=[bos,user]+tok.encode(row['prompt']).ids+[assistant];target=tok.encode((' ' if row['kind'] in ('source_definition','dialogue_grounded') else '')+row['answer']).ids+[eos];full=prefix+target;x=torch.tensor([full[:-1]]);bl=base(x);logits=head(cap['h'],x,torch.tensor([len(prefix)]),bl)[0,len(prefix)-1:];pred=logits.argmax(-1);truth=torch.tensor(target)
 first_wrong=next((i for i,(a,b) in enumerate(zip(pred.tolist(),target)) if a!=b),len(target))
 ids=prefix[:];gen=[]
 for _ in range(min(100,512-len(prefix))):
  x=torch.tensor([ids]);bl=base(x);index=int(head(cap['h'],x,torch.tensor([len(prefix)]),bl)[0,-1].argmax())
  if index==eos:break
  ids.append(index);gen.append(index)
 return {**row,'teacher_forced_token_accuracy':float((pred==truth).float().mean()),'teacher_forced_nll':float(F.nll_loss(logits,truth)),'first_wrong_token':first_wrong,'first_expected':tok.decode([target[first_wrong]]) if first_wrong<len(target) else '', 'first_predicted':tok.decode([int(pred[first_wrong])]) if first_wrong<len(target) else '', 'generated':tok.decode(gen),'exact':tok.decode(gen).strip()==row['answer'].strip()}
for kind in ['dialogue_grounded','source_definition','missing_source','free_dialogue']:
 for row in [r for r in data['dev'] if r.get('kind')==kind][:3]:outputs.append(evaluate(row))
report={'split':'development','not_heldout_test':True,'deployed':False,'rows':outputs}
out=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_native/exposure-diagnostic.json')));out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
for r in outputs: print(json.dumps({k:r[k] for k in ['kind','teacher_forced_token_accuracy','teacher_forced_nll','first_wrong_token','first_expected','first_predicted','generated','exact']},ensure_ascii=True),flush=True)
