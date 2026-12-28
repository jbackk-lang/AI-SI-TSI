"""Gracefully reload only the identified local TSI panel process."""
from pathlib import Path
import json,subprocess,sys,time,urllib.request,urllib.error
ROOT=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
W=Path(__file__).resolve().parent
url='http://127.0.0.1:8791'
def status():
    try:
        with urllib.request.urlopen(url+'/api/status',timeout=3) as response:return json.load(response)
    except (OSError,ValueError):return None
old=status()
if old:
    if old.get('name')!='TSI':raise RuntimeError('Port belongs to another application')
    instance=json.loads((ROOT/'runtime/instance.json').read_text(encoding='utf-8'))
    if instance.get('application')!='TSI-universal' or instance.get('port')!=8791:raise RuntimeError('Unrecognized panel')
    req=urllib.request.Request(url+'/api/stop',data=json.dumps({'token':instance['token']}).encode(),headers={'Origin':url,'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=5) as response:assert json.load(response)['status']=='stopping'
    for _ in range(40):
        if status() is None:break
        time.sleep(.25)
    else:raise RuntimeError('Old panel did not stop')
log=ROOT/'runtime/logic-connection-server.log'
with log.open('ab') as stream:
    process=subprocess.Popen([sys.executable,'-X','utf8','-B',str(ROOT/'server.py'),'--port','8791'],cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
ready=None
for _ in range(80):
    if process.poll() is not None:raise RuntimeError('Panel exited; inspect local log')
    ready=status()
    if ready:break
    time.sleep(.25)
if not ready or ready.get('name')!='TSI':raise RuntimeError('Panel did not become ready')
record=dict(reloaded_existing_panel=bool(old),started_pid=process.pid,port=8791,ready=True,conversation_history_untouched=True)
(W/'logic-connection-20261024-v1/panel-reload.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
print(json.dumps(record))
