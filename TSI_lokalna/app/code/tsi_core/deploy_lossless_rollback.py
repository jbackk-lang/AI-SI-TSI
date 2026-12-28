from pathlib import Path
import torch,json,hashlib,shutil,os,importlib
from system import TSISystem
ROOT=Path(__file__).parent;OUT=ROOT.parents[1]/'outputs/TSI_WDROZENIE_BEZSTRATNE.json';BACKUP=ROOT/'artifacts/deployment_backup_2026_10_14'
if OUT.exists() or BACKUP.exists():raise RuntimeError('Existing activation inspect before duplicate')
rollback=json.loads((ROOT.parents[1]/'outputs/TSI_PIERWSZA_STRATA_COFNIECIE.json').read_text(encoding='utf-8'));verification=json.loads((ROOT.parents[1]/'outputs/TSI_WIEKSZY_BEZSTRATNY_WERYFIKACJA.json').read_text(encoding='utf-8'));assert rollback['status']=='completed' and verification['status']=='completed' and verification['eligible_for_local_activation'];assert rollback['selected_step']==0
selected=Path(rollback['selected_checkpoint']);source=ROOT/'artifacts/best/word_operator_control_50.pt';cp=torch.load(selected,weights_only=True);sp=torch.load(source,weights_only=True);assert hashlib.sha256(selected.read_bytes()).hexdigest()==rollback['selected_sha']
assert all(torch.equal(v,cp['weights'][k]) for k,v in sp['weights'].items());assert all(torch.count_nonzero(cp['weights'][k]).item()==0 for k in ['expansion_operator.weight','expansion_operator.bias','expansion_arguments.weight','expansion_arguments.bias']);assert all(torch.isfinite(v).all() for v in cp['weights'].values())
torch.set_num_threads(1);fresh=json.loads((ROOT/'artifacts/lossless_expanded_verification/fresh_cases_frozen.json').read_text(encoding='utf-8'));models={'source':TSISystem(source),'selected':TSISystem(selected)};parses={};answers={}
for key,m in models.items():
 parses[key]=m.language.interpret_batch([r['instruction'] for r in fresh]);answers[key]=[m.answer_parsed(r['facts'],p)['answer'] for r,p in zip(fresh,parses[key])]
assert parses['source']==parses['selected'] and answers['source']==answers['selected']
BACKUP.mkdir();files=[ROOT/'system.py',ROOT/'TSI_manifest.json',source,selected,ROOT/'artifacts/best/null_gate_75.pt',ROOT/'artifacts/best/logic_100.pt'];prior_active=ROOT/'active_system.json'
if prior_active.exists():files.append(prior_active)
backup=[]
for i,path in enumerate(files):
 target=BACKUP/f'{i:02d}_{path.name}';shutil.copy2(path,target);sha=hashlib.sha256(path.read_bytes()).hexdigest();assert hashlib.sha256(target.read_bytes()).hexdigest()==sha;backup.append(dict(original=str(path.resolve()),backup=str(target.resolve()),sha=sha))
(BACKUP/'manifest.json').write_text(json.dumps(dict(files=backup,previous_active_manifest_present=prior_active.exists()),indent=2),encoding='utf-8')
active_checkpoint=ROOT/'artifacts/best/word_context_large_lossless_rollback_0.pt';assert not active_checkpoint.exists();shutil.copy2(selected,active_checkpoint)
config=dict(version=1,status='active',language_checkpoint=str(active_checkpoint.relative_to(ROOT)),language_sha=hashlib.sha256(active_checkpoint.read_bytes()).hexdigest(),logic_checkpoint='artifacts/best/logic_100.pt',logic_sha=hashlib.sha256((ROOT/'artifacts/best/logic_100.pt').read_bytes()).hexdigest(),memory_checkpoint='artifacts/best/null_gate_75.pt',memory_sha=hashlib.sha256((ROOT/'artifacts/best/null_gate_75.pt').read_bytes()).hexdigest(),source_baseline=str(source.relative_to(ROOT)),source_sha=hashlib.sha256(source.read_bytes()).hexdigest(),native_parser_parameters=248522,combined_parameters_shared_base_once=362610,rollback_step=0,reason='User rollback before first observed loss. V2 step1 first lost answer and genuine interpretation; stage0 exactSOURCE, not learned improvement.',scope='single Polish operation and externally structured facts, notgeneralNL readiness',verification_report=str((ROOT.parents[1]/'outputs/TSI_WIEKSZY_BEZSTRATNY_WERYFIKACJA.json').resolve()),rollback_report=str((ROOT.parents[1]/'outputs/TSI_PIERWSZA_STRATA_COFNIECIE.json').resolve()),fresh_cases_verified=len(fresh),backup_manifest=str((BACKUP/'manifest.json').resolve()))
code=(ROOT/'system.py').read_text(encoding='utf-8-sig');code=code.replace('import torch','import torch,json,hashlib',1).replace('def __init__(self,language_checkpoint,logic_checkpoint=None):','def __init__(self,language_checkpoint=None,logic_checkpoint=None):')
needle="  root=Path(__file__).parent\n  cp=torch.load(language_checkpoint,weights_only=True,map_location='cpu')"
replacement="""  root=Path(__file__).parent
  active=None
  if language_checkpoint is None:
   active=json.loads((root/'active_system.json').read_text(encoding='utf-8'))
   if active.get('status')!='active':raise ValueError('No active TSI language checkpoint')
   for kind in ['language','logic','memory']:
    path=root/active[kind+'_checkpoint']
    if hashlib.sha256(path.read_bytes()).hexdigest()!=active[kind+'_sha']:raise ValueError('Active '+kind+' checkpoint SHA mismatch')
   language_checkpoint=root/active['language_checkpoint']
   if logic_checkpoint is None:logic_checkpoint=root/active['logic_checkpoint']
  self.active_configuration=active
  cp=torch.load(language_checkpoint,weights_only=True,map_location='cpu')"""
assert needle in code;code=code.replace(needle,replacement,1);code=code.replace('  self.language.eval()',"""  self.language.eval()
  if active is not None:
   if self.reasoning.base.checkpoint_sha256!=active['memory_sha']:raise ValueError('Active memory mismatch')
   for parameter in self.language.parameters():parameter.requires_grad_(False)
   for parameter in self.reasoning.logic.parameters():parameter.requires_grad_(False)""",1)
code+="""
if __name__=='__main__':
 import argparse
 parser=argparse.ArgumentParser(description='Local active TSI, single Polish instruction and structured facts')
 parser.add_argument('--facts',required=True,help='JSON name/state records:0true1false2unknown')
 parser.add_argument('--instruction',required=True)
 parser.add_argument('--checkpoint',default=None)
 args=parser.parse_args();result=TSISystem(args.checkpoint).reply(json.loads(args.facts),args.instruction)
 print(json.dumps(result,ensure_ascii=False,indent=2))
"""
compile(code,str(ROOT/'system.py'),'exec');(ROOT/'system.py').write_text(code,encoding='utf-8');temp=ROOT/'active_system.tmp';temp.write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(temp,prior_active)
import system as module
module=importlib.reload(module)
try:
 active=module.TSISystem();assert active.active_configuration['language_sha']==config['language_sha'];assert all(not p.requires_grad for p in active.language.parameters())
 for row,expected in zip(fresh[:12],answers['source'][:12]):assert active.reply(row['facts'],row['instruction'])['answer']==expected
except Exception:
 shutil.copy2(BACKUP/'00_system.py',ROOT/'system.py')
 old=next((x for x in backup if x['original']==str(prior_active.resolve())),None)
 if old:shutil.copy2(old['backup'],prior_active)
 else:prior_active.unlink(missing_ok=True)
 raise
report=dict(status='activated_local_TSI',configuration=config,ten_suite_function_equivalence=True,fresh_selected_checkpoint_verified=len(fresh),default_loader_verified=True,protected_memory_logic_unchanged=True,app8791_changed=False,scope='work/TSI default TSISystem() and system.py command; oldbrowserapp notmodified/restarted. Larger capacity exactoldSOURCE behavior, no learned qualitygain.',ready_for_general_language=False)
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(dict(status=report['status'],step=0,parser_parameters=248522,fresh_cases=len(fresh),backup=str(BACKUP)),ensure_ascii=True),flush=True)
