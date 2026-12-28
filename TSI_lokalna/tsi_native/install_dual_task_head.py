from pathlib import Path
import sys,json,shutil,hashlib,ast,subprocess,datetime
W=Path(__file__).resolve().parent;O=W/'dual-task-head-v3-2026-10-22'
qualification=json.loads((O/'qualification.json').read_text(encoding='utf-8'))
assert qualification['qualified'],'Candidate failed qualification'
checkpoint=O/'candidate.pt';digest=hashlib.sha256(checkpoint.read_bytes()).hexdigest()
report=json.loads((O/'report.json').read_text(encoding='utf-8'))
# Copy only the import closure of the runtime; no trainers or datasets.
names=set();pending=['dual_task_head_v3']
while pending:
    name=pending.pop()
    if name in names:continue
    path=W/(name+'.py')
    if not path.exists():continue
    names.add(name)
    for node in ast.walk(ast.parse(path.read_text(encoding='utf-8-sig'))):
        deps=[node.module.split('.')[0]] if isinstance(node,ast.ImportFrom) and node.module else [a.name.split('.')[0] for a in node.names] if isinstance(node,ast.Import) else []
        pending.extend(n for n in deps if (W/(n+'.py')).is_file() and n not in names)
tag='before-dual-task-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S');deployed=[]
for root in (Path('C:/Users/jback/Downloads/a/TSI-MUZ'),Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'app')))):
    folder=root/'tsi_shared/artifacts/shared_evidence';backup=root/'backups'/tag;backup.mkdir(parents=True)
    for rel in ('tsi_shared/evidence.py','tsi_shared/artifacts/shared_evidence/active.json','tsi_shared/artifacts/shared_evidence/model.pt'):
        dst=backup/rel;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(root/rel,dst)
    runtime=root/'tsi_shared/dual_task_runtime';runtime.mkdir(exist_ok=True)
    for name in names:shutil.copy2(W/(name+'.py'),runtime/(name+'.py'))
    (runtime/'__init__.py').write_text("from pathlib import Path\nimport sys\ndef restore(cp):\n    folder=str(Path(__file__).parent)\n    if folder not in sys.path:sys.path.insert(0,folder)\n    from dual_task_head_v3 import restore_task_head_v3\n    return restore_task_head_v3(cp)\n",encoding='utf-8')
    service=root/'tsi_shared/evidence.py';text=service.read_text(encoding='utf-8')
    text=text.replace("'tsi_unified_h512_matrix_v1'):","'tsi_unified_h512_matrix_v1','tsi_dual_task_matrix_v3'):")
    text=text.replace("        if cp['format']=='tsi_unified_h512_matrix_v1':","        if cp['format']=='tsi_dual_task_matrix_v3':\n            from .dual_task_runtime import restore\n            self.model=restore(cp)\n        elif cp['format']=='tsi_unified_h512_matrix_v1':")
    assert "from .dual_task_runtime import restore" in text
    service.write_text(text,encoding='utf-8')
    shutil.copy2(checkpoint,folder/'model.new');(folder/'model.new').replace(folder/'model.pt')
    old=json.loads((folder/'active.json').read_text(encoding='utf-8'))
    meta={**old,'model_id':'TSI-DUAL-TASK-V3-'+digest[:8],'sha256':digest,'parameters':report['parameters'],'format':'tsi_dual_task_matrix_v3','parent_model':old['model_id'],'parent_sha256':old['sha256'],'scope':'Canonical typed evidence adapter using both preserved native backbones. Learned exhaustive 256 operator basis. Historical retention qualified; no new free-language mastery claim.','qualification':'dual-task-head-v3-2026-10-22','enabled':True,'qualified':True,'active_cores':[1,2]}
    (folder/'active.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    result=subprocess.run([sys.executable,'-X','utf8','-B',str(W/'check_installed_dual_head.py'),str(root)],capture_output=True,text=True,encoding='utf-8',timeout=180,cwd=root)
    if result.returncode:
        for rel in ('tsi_shared/evidence.py','tsi_shared/artifacts/shared_evidence/active.json','tsi_shared/artifacts/shared_evidence/model.pt'):shutil.copy2(backup/rel,root/rel)
        (O/(root.name+'-installation-failed.txt')).write_text(result.stdout+'\n'+result.stderr,encoding='utf-8')
        raise RuntimeError('Application check failed; prior head restored: '+root.name+' '+result.stderr[-800:])
    response=json.loads(result.stdout);(O/(root.name+'-installed-check.json')).write_text(json.dumps(response,ensure_ascii=False,indent=2),encoding='utf-8')
    deployed.append({'application':root.name,'model_id':meta['model_id'],'backup':str(backup),'passed':response['passed'],'active_core_calls':response['active_core_calls']})
    print(json.dumps(deployed[-1],ensure_ascii=False),flush=True)
(O/'deployment.json').write_text(json.dumps({'deployed':deployed,'qualification':qualification,'live_existing_servers_restarted':False},indent=2),encoding='utf-8')
