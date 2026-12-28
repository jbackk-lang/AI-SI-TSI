"""Small controlled decoding/ablation screen. No gradients or live app changes."""
from pathlib import Path
import ast,json,re,sys,hashlib,torch
W=Path(__file__).resolve().parent
sys.path.insert(0,(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
from full_text_source import restore_full_text
torch.set_num_threads(1)
cp=torch.load(W/'full-text-v1/model.pt',weights_only=True,map_location='cpu');model=restore_full_text(cp);tok=model._tokenizer
pad,bos,user,assistant,eos=[tok.token_to_id(s) for s in ['[PAD]','[BOS]','[USER]','[ASSISTANT]','[EOS]']]
tree=ast.parse((W/'train_joint.py').read_text(encoding='utf-8'))
exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='encode'],type_ignores=[]),'packer','exec'))
data=json.loads((W/'curriculum.json').read_text(encoding='utf-8'));rows=[]
for kind in ['dialogue_grounded','source_definition','missing_source','free_dialogue']:rows += [r for r in data['dev'] if r.get('kind')==kind][:2]
def digest():
 h=hashlib.sha256()
 for name,p in model.state_dict().items():h.update(name.encode());h.update(p.detach().numpy().tobytes())
 return h.hexdigest()
before=digest()
@torch.inference_mode()
def generate(original,mode,seed):
 row=dict(original)
 if mode=='question_first' and '\nPytanie:' in row['prompt']:
  source,question=row['prompt'].split('\nPytanie:',1);row['prompt']='Pytanie:'+question+'\n'+source
 p=encode(row);ids=p[0][:p[2]];generated=[];rng=torch.Generator().manual_seed(seed);chosen=None;budget=200 if mode=='longer_budget' else 110
 for _ in range(min(budget,cp['config']['context']-len(ids))):
  x=torch.tensor([ids]);g=torch.tensor([p[3][:p[2]]+[0]*(len(ids)-p[2])]);lp,selection=model(x,torch.tensor([p[2]]),g);scores=lp[0,-1].clone()
  if chosen is None:chosen=int(selection.argmax(-1))
  if mode=='anti_repeat':
   if generated:scores[list(set(generated))]*=1.15
   if len(generated)>=2:
    ban={generated[i+2] for i in range(len(generated)-2) if generated[i:i+2]==generated[-2:]}
    if ban:scores[list(ban)]=-torch.inf
  if mode=='sampling':
   values,indices=(scores/.7).sort(descending=True);probabilities=values.softmax(-1);remove=probabilities.cumsum(-1)-probabilities>.9;probabilities[remove]=0;probabilities/=probabilities.sum();index=int(indices[torch.multinomial(probabilities,1,generator=rng)])
  else:index=int(scores.argmax())
  if index==eos:break
  generated.append(index);ids.append(index)
 text=tok.decode(generated);tags=[int(x) for x in re.findall(r'\[?S(\d+)\]',text)]
 return {'kind':original['kind'],'prompt':row['prompt'],'expected':original['answer'],'generated':text,'exact':text.strip()==original['answer'].strip(),'selected_source':chosen,'source_correct':chosen==p[4],'citation_conflict':any(t!=chosen for t in tags),'output_limit_reached':len(generated)==budget}
results=[]
for mode,seed in [('greedy',41),('longer_budget',41),('anti_repeat',41),('question_first',41),('without_h512',41),('without_role_matrix',41),('sampling',41),('sampling',42),('sampling',43)]:
 model.ablate_h512=mode=='without_h512';model.ablate_roles=mode=='without_role_matrix';model._prompt_memory_cache.clear()
 outputs=[generate(row,mode,seed) for row in rows]
 result={'mode':mode,'seed':seed,'exact':sum(r['exact'] for r in outputs),'source_correct':sum(r['source_correct'] for r in outputs),'citation_conflicts':sum(r['citation_conflict'] for r in outputs),'output_limits':sum(r['output_limit_reached'] for r in outputs),'total':len(outputs),'outputs':outputs}
 results.append(result);print(json.dumps({k:v for k,v in result.items() if k!='outputs'}),flush=True)
model.ablate_h512=False;model.ablate_roles=False;model._prompt_memory_cache.clear()
report={'scope':'Exploratory screen on eight fixed development examples. Sampling seeds must be evaluated together, not selected with an oracle. No training.','results':results,'weights_changed':digest()!=before,'deployed':False,'research_sources':['https://arxiv.org/abs/1904.09751','https://aclanthology.org/2023.emnlp-main.78/']}
(W/'full-text-v1/unlock-probe.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');assert not report['weights_changed']
