from pathlib import Path
import torch,json,hashlib,os
from system import TSISystem
ROOT=Path(__file__).parent;STORE=ROOT/'artifacts/first_loss_rollback';OUT=ROOT.parents[1]/'outputs/TSI_PIERWSZA_STRATA_COFNIECIE.json'
if STORE.exists() or OUT.exists():raise RuntimeError('Existing rollback inspect before duplicate')
replay=json.loads((ROOT.parents[1]/'outputs/TSI_DZIESIEC_EKSPERYMENTOW_WIEKSZY_RDZEN.json').read_text(encoding='utf-8'));assert replay['status']=='completed';STORE.mkdir();torch.set_num_threads(1)
source=ROOT/'artifacts/best/word_operator_control_50.pt';sp=torch.load(source,weights_only=True);folder=ROOT/'artifacts/composition_contract_v2_training/protected';first=torch.load(folder/'step_1.pt',weights_only=True);parent=ROOT/'artifacts/large_argument_historical_replay/step_150.pt';system=TSISystem(parent)
with torch.no_grad():system.language.expansion_operator.weight.zero_();system.language.expansion_operator.bias.zero_();system.language.expansion_arguments.weight.zero_();system.language.expansion_arguments.bias.zero_()
initial=dict(first,weights=system.language.trainable_state(),step=0,next_index=0,scope='Exact V2 preupdate functional SOURCE stage reconstructed from archivedparent150 learnedencoder, residualoutputsZERO; not learned gain',optimizer_initialization='Fresh preupdate optimizer reconstruction; archived trained optimizers remain unchanged')
for n,v in system.language.named_parameters():v.requires_grad_(n.startswith('expansion_'))
opt=torch.optim.AdamW([v for v in system.language.parameters() if v.requires_grad],lr=.0005,weight_decay=0);initial['optimizer']=opt.state_dict();schedule=torch.load(ROOT/'artifacts/composition_contract_v2_training/schedule.pt',weights_only=True);initial['torch_rng']=schedule['torch_rng'];initial['python_rng']=schedule['python_rng'];torch.save(initial,STORE/'stage_0.pt')
for v in system.language.parameters():v.requires_grad_(False)
fixtures=[]
for index,item in enumerate(replay['selection'],1):
 rows=json.loads(Path(item['fixture']).read_text(encoding='utf-8-sig'));old=json.loads((ROOT/'artifacts/replay_ten_experiments_large_core'/f'experiment_{index:02d}.json').read_text(encoding='utf-8'))['arms']['source'];fixtures.append((item,rows,old))
report=dict(scope='Userexplicitrollback instruction overrides prior no-testcheckpointselection for this diagnostic replay. Find first chronological V2 step losing anypreviouscorrectanswer OR genuineinterpretation on tenknownsuites; choose immediately preceding step. No training/weightupdates. Fresh final verification still required before deployment.',steps=[],first_loss=None,selected_step=0,selected_checkpoint=str((STORE/'stage_0.pt').resolve()),status='running')
def save():
 tmp=OUT.with_suffix('.tmp');tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(tmp,OUT)
save();previous=STORE/'stage_0.pt';checked_weights=[]
for step in range(1,51):
 path=folder/f'step_{step}.pt';cp=torch.load(path,weights_only=True);assert all(torch.equal(v,cp['weights'][k]) for k,v in sp['weights'].items());system.language.load_trainable_state(cp['weights']);loss=None;cases=0
 for item,rows,baseline in fixtures:
  if loss:break
  with torch.no_grad():
   for start in range(0,len(rows),64):
    parsed=system.language.interpret_batch([r['instruction'] for r in rows[start:start+64]])
    for j,p in enumerate(parsed):
     index=start+j;row=rows[index];old=baseline[index];cases+=1
     if p==old['parsed']:continue
     expected=row['arguments'][:1] if row['operator'] in ['READ','NOT'] else row['arguments'];genuine=p['operator']==row['operator'] and p['arguments']==expected;answer=['prawda','fałsz','nieznane'].index(system.answer_parsed(row['facts'],p)['answer']);semantic_loss=old['flags']['semantic'] and not(genuine and answer==row['gold']);answer_loss=old['flags']['answer'] and answer!=row['gold']
     if semantic_loss or answer_loss:
      loss=dict(step=step,experiment=item['experiment'],case_index=index,instruction=row['instruction'],source=old,candidate=dict(parsed=p,answer=answer),semantic_loss=bool(semantic_loss),answer_loss=bool(answer_loss));break
    if loss:break
  if loss:break
 report['steps'].append(dict(step=step,checked_cases=cases,loss_detected=loss is not None))
 print(json.dumps(dict(step=step,cases=cases,first_loss=loss is not None)),flush=True)
 if loss:
  report['first_loss']=loss;report['selected_step']=step-1;report['selected_checkpoint']=str(previous.resolve());break
 previous=path;report['selected_step']=step;report['selected_checkpoint']=str(path.resolve());save()
report['status']='completed';report['source_sha']=hashlib.sha256(source.read_bytes()).hexdigest();report['selected_sha']=hashlib.sha256(Path(report['selected_checkpoint']).read_bytes()).hexdigest();save();print(json.dumps(dict(selected_step=report['selected_step'],first_loss_step=report['first_loss']['step'] if report['first_loss'] else None)),flush=True)
