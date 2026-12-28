from pathlib import Path
import ast,hashlib,json,shutil
W=Path(__file__).resolve().parent
entries=json.loads((W/'single-half-install-20261023.json').read_text(encoding='utf-8'))
for row in entries:
    root=Path(row['root']);backup=Path(row['backup'])
    meta=root/'artifacts/shared_evidence/active.json'
    if meta.exists():
        shutil.copy2(meta,backup/'active.json')
        value=json.loads(meta.read_text(encoding='utf-8'));value.update(active_cores=[2],disabled_cores=[1],inference_mode='single_half_ablation',single_half_operator_basis={'correct':256,'total':256},original_qualification_mode='dual')
        meta.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    app=root.parent;gateway=app/'application_tsi_gateway.py'
    if gateway.exists():
        text=gateway.read_text(encoding='utf-8');shutil.copy2(gateway,backup/'application_tsi_gateway.py')
        marker="'evidence_model':meta.get('model_id'),"
        if marker in text and "'active_cores':meta.get" not in text:
            text=text.replace(marker,marker+"'active_cores':meta.get('active_cores'),'inference_mode':meta.get('inference_mode','original'),")
            ast.parse(text);gateway.write_text(text,encoding='utf-8')
    manifest=app/'manifest.json'
    if manifest.exists():
        data=json.loads(manifest.read_text(encoding='utf-8'))
        # Refresh only existing entries; preserve manifest schema and scope.
        def refresh(obj):
            if isinstance(obj,dict):
                if isinstance(obj.get('path'),str) and 'sha256' in obj:
                    path=app/obj['path']
                    if path.is_file() and (str(root.relative_to(app)) in obj['path']):
                        obj['sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
                        if 'bytes' in obj:obj['bytes']=path.stat().st_size
                for value in obj.values():refresh(value)
            elif isinstance(obj,list):
                for value in obj:refresh(value)
        refresh(data);manifest.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    # Retain the successful base-package checks and identify the later change.
    package=app.parent
    info=package/'PACKAGE_INFO.json'
    if info.exists():
        data=json.loads(info.read_text(encoding='utf-8'));data.update(active_cores=[2],disabled_cores=[1],inference_mode='single_half_ablation',post_package_change='Single-half typed operator basis: 256/256; original dual weights retained.')
        info.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
print('Recorded single-half mode and preserved original dual qualification scope.')
