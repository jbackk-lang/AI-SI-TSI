from pathlib import Path
import json,re,hashlib,shutil,zipfile,pickletools,collections
R=Path(__file__).parent.resolve();O=R.parents[1]/'outputs';regpath=R/'model_registry.json';reg=json.loads(regpath.read_text(encoding='utf-8'));models=reg['models'];by_path={str(Path(m['path']).resolve()):m for m in models};keep={};groups=collections.defaultdict(list)
def retain(p,why):
 key=str(Path(p).resolve())
 if key in by_path:keep.setdefault(key,set()).add(why)
def resolve_reference(value):
 if not isinstance(value,str) or not value.lower().endswith('.pt'):return
 clean=value.replace('\\','/');candidates=[Path(clean),R/clean]
 if 'artifacts/' in clean:candidates.append(R/clean[clean.index('artifacts/'):])
 for p in candidates:
  if p.is_absolute() and p.exists():retain(p,'explicit report/config/dependency reference')
def strings(value):
 if isinstance(value,str):yield value
 elif isinstance(value,dict):
  for v in value.values():yield from strings(v)
 elif isinstance(value,list):
  for v in value:yield from strings(v)
for m in models:
 p=Path(m['path']).resolve();assert p.is_relative_to(R)
 if not p.is_relative_to(R/'artifacts'):retain(p,'outside archive: untouched');continue
 if 'best' in p.parts or any('backup' in part for part in p.parts):retain(p,'selected best or backup')
 match=re.fullmatch(r'(.*?)[_-](\d+)\.pt',p.name)
 if match:groups[(str(p.parent),match[1])].append((int(match[2]),m))
 else:retain(p,'initial/transfer/non-intermediate named state')
for group,items in groups.items():
 ordered=sorted(items)
 if len(ordered)<4:
  for _,m in ordered:retain(m['path'],'short stage all states kept')
 else:
  retain(ordered[0][1]['path'],'stage first checkpoint');retain(ordered[-1][1]['path'],'stage final checkpoint')
  previous=None
  for _,m in ordered:
   architecture=(m.get('model_kind'),m.get('expansion_width_per_direction'),m.get('stored_parameters_excluding_memory_prefix'))
   if previous and architecture!=previous[0]:retain(previous[1]['path'],'before architecture change');retain(m['path'],'after architecture change')
   previous=(architecture,m)
for path in list(O.glob('*.json'))+[R/'active_system.json',R/'module_policy.json']:
 if path.name.startswith(('TSI_REJESTR','TSI_SREDNI_RDZEN_PORZADKI')):continue
 try:
  report=json.loads(path.read_text(encoding='utf-8-sig'))
  for value in strings(report):resolve_reference(value)
 except (OSError,ValueError):pass
# Best measured TRAIN loss from report mappings, not a claim of generalization.
for script in R.glob('*.py'):
 text=script.read_text(encoding='utf-8-sig');folder=re.search(r"STORE=ROOT/'([^']+)'",text);out=re.search(r"OUT=ROOT\.parents\[1\]/'outputs/([^']+)'",text)
 if not folder or not out:continue
 reportpath=O/out.group(1)
 if not reportpath.exists():continue
 try:report=json.loads(reportpath.read_text(encoding='utf-8-sig'))
 except ValueError:continue
 checks=report.get('checks',[]) if isinstance(report,dict) else [];measured=[]
 for check in checks:
  if not isinstance(check,dict) or not isinstance(check.get('step'),int):continue
  for key in ['relative_squared_error','train_loss','loss']:
   if isinstance(check.get(key),(int,float)):measured.append((check[key],check['step']));break
 if measured:retain(R/folder.group(1)/('step_'+str(min(measured)[1])+'.pt'),'lowest reported training loss in stage')
# Close dependencies of retained checkpoints by safe metadata only.
processed=set()
while True:
 pending=[p for p in keep if p not in processed]
 if not pending:break
 for p in pending:
  processed.add(p)
  try:
   with zipfile.ZipFile(p) as z:raw=z.read(next(n for n in z.namelist() if n.endswith('/data.pkl')))
   for op,value,_ in pickletools.genops(raw):
    if op.name in ['BINUNICODE','SHORT_BINUNICODE','UNICODE']:resolve_reference(value)
  except Exception:pass
remove=[]
for m in models:
 p=Path(m['path']).resolve()
 if str(p) in keep:continue
 assert p.is_relative_to(R/'artifacts') and not p.is_symlink();assert re.fullmatch(r'(.*?)[_-](\d+)\.pt',p.name);remove.append(m)
active=json.loads((R/'active_system.json').read_text(encoding='utf-8'));critical=[R/active[k] for k in ['language_checkpoint','logic_checkpoint','memory_checkpoint','source_baseline']];critical_sha={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in critical};assert all(str(p.resolve()) in keep for p in critical)
manifest=dict(status='prepared',authorization='User: find turning points in full register and delete intermediates',selection='Keep stage first/final, architecture boundaries, selectedbest/backups, explicitly reported checkpoints, lowest reported TRAIN loss where mapped, recursive checkpointdependencies; data untouched',removed_count=len(remove),removed_logical_bytes=sum(m['bytes'] for m in remove),kept_count=len(keep),kept_logical_bytes=sum(by_path[p]['bytes'] for p in keep),kept=[dict(by_path[p],reasons=sorted(why)) for p,why in keep.items()],removed=remove)
manifestpath=O/'TSI_MODELE_PUNKTY_ZWROTNE_PORZADKI.json';manifestpath.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8');backup=R/'model_registry_before_turningpoint_cleanup.json';backup.write_bytes(regpath.read_bytes())
for m in remove:
 p=Path(m['path']).resolve();assert p.is_relative_to(R/'artifacts');p.unlink()
assert all(p.exists() and hashlib.sha256(p.read_bytes()).hexdigest()==critical_sha[str(p)] for p in critical)
inv=json.loads((R/'training_data_inventory.json').read_text(encoding='utf-8'));assert all(Path(x['path']).exists() for x in inv['data']+inv['unclassified']);reg['models']=[m for m in models if str(Path(m['path']).resolve()) in keep];reg['summary'].update(models=len(reg['models']),model_bytes=sum(m['bytes'] for m in reg['models']));reg['summary']['files_scanned']=len(reg['models'])+len(inv['data'])+len(inv['unclassified']);reg['summary']['all_pt_bytes']=reg['summary']['model_bytes']+reg['summary']['data_bytes']+reg['summary']['unclassified_bytes'];reg['cleanup_manifest']=str(manifestpath);regpath.write_text(json.dumps(reg,ensure_ascii=False,indent=2),encoding='utf-8');(O/'TSI_REJESTR_MODELI_PODSUMOWANIE.json').write_text(json.dumps(reg['summary'],indent=2),encoding='utf-8');manifest.update(status='completed',critical_hashes_unchanged=True,data_untouched=True,free_bytes_after=shutil.disk_usage(R).free);manifestpath.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
lines=['# Rejestr modeli TSI — zachowane punkty zwrotne','',f"Modele i kopie: **{len(reg['models'])} plików, {reg['summary']['model_bytes']/1e9:.3f} GB**.",f"Aktywny: **{reg['active_model_id']}**",'','Usunięto tylko pośrednie stany wskazane w manifeście. Bazy, aktywny model, wybrane najlepsze, kopie, początki/końce etapów, zmiany architektury i zależności zachowane. Dane treningowe/testowe nie były usuwane.','', '| ID | MB | Powód zachowania | Plik |','|---|---:|---|---|']
for m in reg['models']:lines.append(f"| {m['id']} | {m['bytes']/1e6:.3f} | {'; '.join(sorted(keep[str(Path(m['path']).resolve())]))} | {Path(m['path']).relative_to(R).as_posix()} |")
(O/'TSI_REJESTR_MODELI.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
with (O/'TSI_STAN_NADZORU.md').open('a',encoding='utf-8') as f:f.write('\nUSER authorized turningpoint cleanup ofALLmodels: removed'+str(len(remove))+'intermediates/'+str(manifest['removed_logical_bytes'])+'bytes; kept'+str(len(keep))+'/'+str(manifest['kept_logical_bytes'])+'bytes permanifestTSI_MODELE_PUNKTY_ZWROTNE_PORZADKI.json. Active/base/corehashes unchanged,datauntouched, fullregistry refreshed. Prior allstatespreserve overridden only authorizedintermediates. Neverresume deletedsteps.\n')
print(json.dumps({k:v for k,v in manifest.items() if k not in ['kept','removed']}),flush=True)
