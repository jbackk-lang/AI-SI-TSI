from pathlib import Path
import torch,json,hashlib
R=Path(__file__).parent.resolve();O=R.parents[1]/'outputs';torch.set_num_threads(1);reg=json.loads((R/'model_registry.json').read_text(encoding='utf-8'));assert reg['version']==2;inv=json.loads((R/'training_data_inventory.json').read_text(encoding='utf-8'));remaining=[];fixed=[]
for entry in inv['data']:
 try:
  cp=torch.load(entry['path'],weights_only=True,map_location='cpu');weights=None;field=None
  if isinstance(cp,dict):
   for key in ['weights','model_state_dict','state_dict','model_state','model','network_state_dict','model_weights','language_weights']:
    v=cp.get(key)
    if isinstance(v,dict) and v and all(isinstance(x,torch.Tensor) for x in v.values()):weights=v;field=key;break
   if weights is None and cp and all(isinstance(v,torch.Tensor) for v in cp.values()) and any(k in ['weight','bias'] or k.endswith('.weight') or k.endswith('.bias') for k in cp):weights=cp;field='root_state_dict'
  if weights is None:remaining.append(entry);continue
  p=Path(entry['path']);sha=hashlib.sha256(p.read_bytes()).hexdigest();count=sum(v.numel() for k,v in weights.items() if not k.startswith('memory.'));width=cp.get('expansion_width',0);step=cp.get('step',0);entry.update(classification='model',id=f'TSI-RECOVERED-{len(fixed)+1:04d}-H{width}-P{count}-S{step}-{sha[:8]}',model_kind=cp.get('model_kind','unspecified'),state_field=field,stored_parameters_excluding_memory_prefix=count,expansion_width_per_direction=width,training_step=step,checkpoint_sha256=sha,identity_fingerprint=sha,hash_scope='checkpoint SHA256',active=False,exact_file_copy_of=None);fixed.append(entry)
 except Exception as e:entry['classification']='unclassified';entry['error']=str(e)[:300];inv['unclassified'].append(entry)
reg['models']+=fixed;models=reg['models'];unknown=inv['unclassified'];summary=dict(files_scanned=len(models)+len(remaining)+len(unknown),models=len(models),model_bytes=sum(x['bytes'] for x in models),data_files=len(remaining),data_bytes=sum(x['bytes'] for x in remaining),unclassified_files=len(unknown),unclassified_bytes=sum(x['bytes'] for x in unknown),all_pt_bytes=sum(x['bytes'] for x in models+remaining+unknown));reg['summary']=summary;inv.update(summary=summary,data=remaining);(R/'model_registry.json').write_text(json.dumps(reg,ensure_ascii=False,indent=2,default=str),encoding='utf-8');(R/'training_data_inventory.json').write_text(json.dumps(inv,ensure_ascii=False,indent=2,default=str),encoding='utf-8');(O/'TSI_REJESTR_MODELI_PODSUMOWANIE.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');lines=['# Pełny rejestr zachowanych modeli TSI','',f"Aktywny: **{reg['active_model_id']}**",'',f"Modele i ich kopie: **{len(models)} plików, {summary['model_bytes']/1e9:.3f} GB**.",f"Dane: {len(remaining)} plików, {summary['data_bytes']/1e9:.3f} GB. Niesklasyfikowane: {len(unknown)}.",'','Wszystkie zachowane pliki .pt w work/TSI są ujęte. Usunięte pliki nie są zachowanymi modelami. Rozmiar pliku obejmuje także stan wznowienia, jeśli obecny. PNone oznacza nieodczytaną liczbę parametrów starego formatu, a nie zero.','', '| ID | Aktywny | Rodzaj | Rozmiar MB | Plik |','|---|---|---|---:|---|']
for m in models:lines.append(f"| {m['id']} | {'TAK' if m['active'] else ''} | {m['model_kind']} | {m['bytes']/1e6:.3f} | {Path(m['path']).relative_to(R).as_posix()} |")
(O/'TSI_REJESTR_MODELI.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
with (O/'TSI_STAN_NADZORU.md').open('a',encoding='utf-8') as f:f.write('\nFULLregistry finalverifieddatafallback: '+json.dumps(summary)+'; extra'+str(len(fixed))+'flatweight models recovered. Every retained.pt accounted, data separated.\n')
print(json.dumps(dict(status='complete',recovered=len(fixed),summary=summary)))
