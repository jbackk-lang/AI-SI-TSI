"""Install assessed session/reader fixes; preserve all model checkpoints."""
import ast, hashlib, json, shutil, subprocess, time, urllib.request
from pathlib import Path
ROOT=Path(__file__).parent
APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
CAND=ROOT/'conversation-fix-20261102'

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    assessment=json.loads((ROOT/'FRESH_DIALOGUES_CANDIDATE_20261102.json').read_text(encoding='utf-8'))
    regression=json.loads((CAND/'SOURCE_RELATIONS_V3_PLAN_CHECK_20261101.json').read_text(encoding='utf-8'))
    assert assessment['passed']==27 and assessment['total']==30
    assert regression['passed']==regression['total']==35
    pinned=ROOT/'GROUNDED_RUNTIME_20261101.json'
    weights=json.loads(pinned.read_text(encoding='utf-8'))
    checkpoint=Path(weights['checkpoint'])
    before=digest(checkpoint)
    assert before==weights['sha256']
    mapping=[(CAND/name,APP/name) for name in ('assistant.py','grounded_sentence_service.py','conversation_control.py')]
    mapping += [(CAND/name,ROOT/name) for name in ('native_source_commands_20261101.py','source_clause_relations_20261101.py')]
    backup=ROOT/'backups/conversation-fix-20261102'
    changes=[]
    for source,target in mapping:
        ast.parse(source.read_text(encoding='utf-8'))
        saved=backup/('app' if target.parent==APP else 'reader')/target.name
        saved.parent.mkdir(parents=True,exist_ok=True)
        old=digest(target) if target.exists() else None
        if target.exists() and not saved.exists():shutil.copy2(target,saved)
        shutil.copy2(source,target)
        changes.append(dict(file=str(target),before=old,after=digest(target)))
    assert digest(checkpoint)==before
    instance=APP/'runtime/instance.json'
    restarting=False
    if instance.exists():
        info=json.loads(instance.read_text(encoding='utf-8'))
        base='http://127.0.0.1:'+str(info['port'])
        try:
            with urllib.request.urlopen(base+'/api/activity',timeout=5) as response:activity=json.load(response)
            if activity.get('busy'):
                raise RuntimeError('Active user request: files installed but restart deferred')
            request=urllib.request.Request(base+'/api/stop',data=json.dumps({'token':info['token']}).encode(),headers={'Origin':base,'Content-Type':'application/json'})
            with urllib.request.urlopen(request,timeout=5) as response:json.load(response)
            for _ in range(60):
                if not instance.exists():break
                time.sleep(.25)
            else:raise RuntimeError('Old server did not finish; not launching a duplicate')
            restarting=True
        except urllib.error.URLError:
            # Do not infer that the old server is stopped from one failed call.
            raise RuntimeError('Cannot confirm current server; installed files, no duplicate started')
    python=(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'python/python.exe'))
    with (APP/'runtime/conversation-fix-20261102.stdout.log').open('ab') as stdout, (APP/'runtime/conversation-fix-20261102.stderr.log').open('ab') as stderr:
        process=subprocess.Popen([python,'-X','utf8','-B',str(APP/'server.py'),'--port','8791'],cwd=APP,
            stdout=stdout,stderr=stderr,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    for _ in range(90):
        if process.poll() is not None:raise RuntimeError('Updated server stopped; inspect local log')
        try:
            with urllib.request.urlopen('http://127.0.0.1:8791/api/health',timeout=1) as response:health=json.load(response)
            if health.get('application')=='TSI-universal':break
        except (OSError,ValueError):time.sleep(.5)
    else:raise RuntimeError('Updated server not ready')
    report=dict(installed=True,restarted=restarting,changes=changes,weights_sha256=before,weights_unchanged=digest(checkpoint)==before,
        assessed_turns=30,passed_turns=27,previous_rules=35,remaining=['weather_cause_clause','English_source_roles'])
    (ROOT/'CONVERSATION_FIX_DEPLOYED_20261102.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('changes','weights_sha256')},ensure_ascii=False))

if __name__=='__main__':main()
