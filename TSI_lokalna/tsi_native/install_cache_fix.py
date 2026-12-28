from pathlib import Path
import json,ast,shutil,datetime
W=Path(__file__).resolve().parent
report=json.loads((W/'prompt-cache-validation-20261023.json').read_text(encoding='utf-8'));assert all(v==0 for v in report['fixed'].values()) and report['batch_cache']['repeat_exact']
fixed=(W/'full_text_source.py').read_text(encoding='utf-8');start=fixed.index('        if not self.training and not torch.is_grad_enabled():',fixed.index('    def represent('));end=fixed.index('        memory =',start);new=fixed[start:end]
old="        if b == 1 and not self.training and not torch.is_grad_enabled():\n            cache_key = (str(tokens.device), str(native.dtype), tuple(tokens[0, :prompt_length].tolist()))\n"
roots=[Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/tsi_full_text'))),Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/training/web_learning_loop'))),Path('C:/Users/jback/Downloads/a/TSI-MUZ/tsi_shared/dual_task_runtime'),Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app/tsi_shared/dual_task_runtime')))]
changes=[]
for root in roots:
 p=root/'full_text_source.py';s=p.read_text(encoding='utf-8')
 if old not in s:
  if new in s:continue
  raise RuntimeError('Unexpected runtime variant: '+str(p))
 b=root/'backups'/('cache-fix-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'));b.mkdir(parents=True);shutil.copy2(p,b/p.name)
 s=s.replace(old,new);ast.parse(s);p.write_text(s,encoding='utf-8');changes.append(str(p))
 if root.name=='dual_task_runtime':
  meta=root.parent/'artifacts/shared_evidence/active.json';d=json.loads(meta.read_text(encoding='utf-8'));shutil.copy2(meta,b/'active.json');d['runtime_patch']='prompt-cache-roles-and-parameter-versions-v2';meta.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
(W/'cache-fix-deployment-20261023.json').write_text(json.dumps({'changed':changes,'weights_changed':False,'running_processes_restarted':False,'validation':report},ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({'changed':len(changes),'weights_changed':False,'running_processes_restarted':False}))
