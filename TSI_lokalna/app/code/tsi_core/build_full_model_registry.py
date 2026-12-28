from pathlib import Path
import torch,json,hashlib,os
R=Path(__file__).parent.resolve();O=R.parents[1]/'outputs';torch.set_num_threads(1);registry=R/'model_registry.json';old=json.loads(registry.read_text(encoding='utf-8'));oldmap={str(Path(v['checkpoint_path']).resolve()):v['id'] for v in old['models']};backup=R/'model_registry_selected5_backup.json'
if not backup.exists():backup.write_bytes(registry.read_bytes())
files=sorted(R.rglob('*.pt'));models=[];data=[];unknown=[];serial=6;cfg=json.loads((R/'active_system.json').read_text(encoding='utf-8'));activepath=(R/cfg['language_checkpoint']).resolve();hashfirst={}
def digest(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
from concurrent.futures import ThreadPoolExecutor

import zipfile,pickletools
oldrecords={str(Path(x['checkpoint_path']).resolve()):x for x in old['models']}
def inspect_file(p):
 entry=dict(path=str(p),bytes=p.stat().st_size)
 try:
  with zipfile.ZipFile(p) as z:
   name=next(n for n in z.namelist() if n.endswith('/data.pkl') or n=='data.pkl');raw=z.read(name)
  ops=list(pickletools.genops(raw));strings=[v for op,v,_ in ops if op.name in ['BINUNICODE','SHORT_BINUNICODE','UNICODE']]
  weightnames=[v for v in strings if isinstance(v,str) and (v.endswith('.weight') or v.endswith('.bias') or 'weight_ih_l' in v or 'weight_hh_l' in v)]
  if not weightnames:entry['classification']='data';return entry
  def scalar(key,default):
   for i,(op,value,_) in enumerate(ops):
    if value==key:
     for q,v,_ in ops[i+1:i+8]:
      if q.name in ['MEMOIZE','BINPUT','LONG_BINPUT']:continue
      if q.name in ['BININT','BININT1','BININT2','INT','LONG','LONG1','LONG4','BINUNICODE','SHORT_BINUNICODE','UNICODE']:return v
      return default
   return default
  existing=oldrecords.get(str(p.resolve()),{});width=scalar('expansion_width',existing.get('expansion_width_per_direction',0));step=scalar('step',existing.get('training_step',0));count=scalar('native_parser_parameters',existing.get('native_parser_parameters'))
  kind=scalar('model_kind',existing.get('model_kind','unspecified'));sha=existing.get('sha256');fingerprint=sha or hashlib.sha256(str(p.relative_to(R)).encode()).hexdigest()
  entry.update(classification='model',model_kind=kind,state_field='checkpoint model tensor keys in safe pickle metadata',stored_parameters_excluding_memory_prefix=count,expansion_width_per_direction=width,training_step=step,checkpoint_sha256=sha,identity_fingerprint=fingerprint,hash_scope='checkpoint SHA256' if sha else 'path identity only, weights hash not calculated',active=p.resolve()==activepath)
 except zipfile.BadZipFile:
  try:
   cp=torch.load(p,map_location='cpu',weights_only=True);weights=cp.get('weights',cp.get('model_state_dict',{})) if isinstance(cp,dict) else {}
   if isinstance(weights,dict) and weights and all(isinstance(x,torch.Tensor) for x in weights.values()):
    sha=digest(p);entry.update(classification='model',model_kind=str(cp.get('model_kind','unspecified')),state_field='weights',stored_parameters_excluding_memory_prefix=sum(v.numel() for k,v in weights.items() if not k.startswith('memory.')),expansion_width_per_direction=cp.get('expansion_width',0),training_step=cp.get('step',0),checkpoint_sha256=sha,identity_fingerprint=sha,hash_scope='checkpoint SHA256',active=p.resolve()==activepath)
   else:entry['classification']='data'
  except Exception as error:entry.update(classification='unclassified',error=str(error)[:300])
 except Exception as error:entry.update(classification='unclassified',error=str(error)[:300])
 return entry
with ThreadPoolExecutor(max_workers=4) as pool:
 for i,entry in enumerate(pool.map(inspect_file,files),1):
  if entry['classification']=='model':
   sha=entry['identity_fingerprint'];modelid=oldmap.get(str(Path(entry['path']).resolve()))
   if modelid is None:modelid=f"TSI-{serial:05d}-H{entry['expansion_width_per_direction']}-P{entry['stored_parameters_excluding_memory_prefix']}-S{entry['training_step']}-{sha[:8]}";serial+=1
   entry.update(id=modelid,exact_file_copy_of=hashfirst.get(sha) if entry['checkpoint_sha256'] else None);hashfirst.setdefault(sha,entry['path']);models.append(entry)
  elif entry['classification']=='data':data.append(entry)
  else:unknown.append(entry)
  if i%500==0:
   progress=dict(scanned=i,total=len(files),models=len(models),data=len(data),unclassified=len(unknown));print(json.dumps(progress),flush=True);(O/'TSI_REJESTR_POSTEP.json').write_text(json.dumps(progress),encoding='utf-8')
active=next(m for m in models if m['active']);summary=dict(files_scanned=len(files),models=len(models),model_bytes=sum(x['bytes'] for x in models),data_files=len(data),data_bytes=sum(x['bytes'] for x in data),unclassified_files=len(unknown),unclassified_bytes=sum(x['bytes'] for x in unknown),all_pt_bytes=sum(x['bytes'] for x in models+data+unknown))
result=dict(version=2,scope='Every retained .pt file under work/TSI indexed using safe archive metadata; legacyfiles weights_only=True; all model copies included individually; data and unclassified separate',active_model_id=active['id'],summary=summary,models=models)
tmp=registry.with_suffix('.tmp');tmp.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');os.replace(tmp,registry);(R/'training_data_inventory.json').write_text(json.dumps(dict(summary=summary,data=data,unclassified=unknown),ensure_ascii=False,indent=2),encoding='utf-8');cfg['model_id']=active['id'];(R/'active_system.json').write_text(json.dumps(cfg,indent=2),encoding='utf-8')
lines=['# Pełny rejestr zachowanych modeli TSI','',f"Aktywny: **{active['id']}**",'',f"Modele i ich kopie: **{len(models)} plików, {summary['model_bytes']/1e9:.3f} GB**.",f"Dane treningowe/testowe: {len(data)} plików, {summary['data_bytes']/1e9:.3f} GB.",f"Niesklasyfikowane: {len(unknown)} plików, {summary['unclassified_bytes']/1e9:.3f} GB. Nie zaliczono ich bez dowodu do modeli.",'','Zakres: wszystkie zachowane pliki .pt w work/TSI. Usuniętych wcześniej plików nie ma na dysku; rejestr zachowanych modeli ich nie obejmuje. Rozmiary są rozmiarami plików, zawierającymi także stan optymalizatora i wznowienia, jeśli został zapisany.','', '| ID | Aktywny | Rodzaj | Rozmiar MB | Plik |','|---|---|---|---:|---|']
for m in models:lines.append(f"| {m['id']} | {'TAK' if m['active'] else ''} | {m['model_kind']} | {m['bytes']/1e6:.3f} | {Path(m['path']).relative_to(R).as_posix()} |")
(O/'TSI_REJESTR_MODELI.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');(O/'TSI_REJESTR_MODELI_PODSUMOWANIE.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
with (O/'TSI_STAN_NADZORU.md').open('a',encoding='utf-8') as f:f.write('\nUSER requires FULLmodelregistry not5selected. Complete scan inventory: '+json.dumps(summary)+'. model_registry.json every modelcopy, training_data_inventory.json data+unknown separately, readableoutputs/TSI_REJESTR_MODELI.md. Activeweights unchanged.\n')
print(json.dumps(dict(status='completed',summary=summary,active=active['id'])),flush=True)
