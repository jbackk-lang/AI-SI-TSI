import ast,hashlib,json,shutil,subprocess,time,urllib.request
from pathlib import Path
ROOT=Path(__file__).parent
APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
CAND=ROOT/'source-roles-20261102'

def main():
    grammar=json.loads((ROOT/'SOURCE_ROLES_CHECK_20261102.json').read_text(encoding='utf-8'))
    conversation=json.loads((ROOT/'FRESH_DIALOGUES_SOURCE_ROLES_20261102.json').read_text(encoding='utf-8'))
    assert grammar['passed']==grammar['total']==18 and grammar['regression']==dict(passed=35,total=35)
    assert conversation['passed']==conversation['total']==30
    manifest=json.loads((ROOT/'GROUNDED_RUNTIME_20261101.json').read_text(encoding='utf-8'))
    before=hashlib.sha256(Path(manifest['checkpoint']).read_bytes()).hexdigest()
    assert before==manifest['sha256']
    backup=ROOT/'backups/source-roles-20261102';backup.mkdir(parents=True,exist_ok=True)
    for name in ('native_source_commands_20261101.py','source_clause_relations_20261101.py'):
        ast.parse((CAND/name).read_text(encoding='utf-8'))
        if not (backup/name).exists():shutil.copy2(ROOT/name,backup/name)
        shutil.copy2(CAND/name,ROOT/name)
    # english_source_roles lives next to the original lexical configuration.
    ast.parse((ROOT/'english_source_roles_20261102.py').read_text(encoding='utf-8'))
    instance=APP/'runtime/instance.json'
    info=json.loads(instance.read_text(encoding='utf-8'));base='http://127.0.0.1:'+str(info['port'])
    with urllib.request.urlopen(base+'/api/activity',timeout=5) as response:activity=json.load(response)
    if activity.get('busy'):raise RuntimeError('Files installed; restart deferred while user request is active')
    request=urllib.request.Request(base+'/api/stop',data=json.dumps({'token':info['token']}).encode(),headers={'Origin':base,'Content-Type':'application/json'})
    with urllib.request.urlopen(request,timeout=5) as response:json.load(response)
    for _ in range(60):
        if not instance.exists():break
        time.sleep(.25)
    else:raise RuntimeError('Old server still active; no duplicate launched')
    with (APP/'runtime/source-roles-20261102.stdout.log').open('ab') as stdout,(APP/'runtime/source-roles-20261102.stderr.log').open('ab') as stderr:
        p=subprocess.Popen([(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'python/python.exe')),'-X','utf8','-B',str(APP/'server.py'),'--port','8791'],cwd=APP,stdout=stdout,stderr=stderr,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    for _ in range(90):
        if p.poll() is not None:raise RuntimeError('Restart failed; inspect local log')
        try:
            with urllib.request.urlopen(base+'/api/health',timeout=1) as response:health=json.load(response)
            if health.get('application')=='TSI-universal':break
        except OSError:time.sleep(.5)
    else:raise RuntimeError('Updated panel not ready')
    report=dict(installed=True,grammar=18,retained_grammar=35,conversation=30,weights_unchanged=hashlib.sha256(Path(manifest['checkpoint']).read_bytes()).hexdigest()==before)
    (ROOT/'SOURCE_ROLES_DEPLOYED_20261102.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report),flush=True)

if __name__=='__main__':main()
