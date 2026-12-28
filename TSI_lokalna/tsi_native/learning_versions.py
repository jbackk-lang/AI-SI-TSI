"""Checkpoint lineage and queued rollback; never replace a live trainer's weights."""
from pathlib import Path
import json,shutil,time,uuid
def atomic_json(path,value):
    tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(path)
def ensure_history(root,memory):
    root=Path(root);path=root/'versions.json'
    if path.exists():return json.loads(path.read_text(encoding='utf-8'))
    (root/'snapshots').mkdir(exist_ok=True)
    name='snapshots/version-'+uuid.uuid4().hex+'.pt'
    shutil.copy2(root/('accepted.pt' if (root/'accepted.pt').exists() else 'initial.pt'),root/name)
    history={'active':0,'entries':[{'checkpoint':name,'memory':dict(memory),'time':time.time(),'label':'Punkt początkowy'}]}
    atomic_json(path,history);return history
def record_version(root,memory,cycle):
    root=Path(root);history=ensure_history(root,{})
    name='snapshots/version-'+uuid.uuid4().hex+'.pt';shutil.copy2(root/'accepted.pt',root/name)
    history['entries']=history['entries'][:history['active']+1]+[{'checkpoint':name,'memory':dict(memory),'time':time.time(),'label':f'Zaakceptowana runda {cycle}'}]
    history['active']=len(history['entries'])-1;atomic_json(root/'versions.json',history)
def apply_pending(root):
    root=Path(root);request=root/'rollback_request.json'
    if not request.exists():return None
    history=json.loads((root/'versions.json').read_text(encoding='utf-8'));command=json.loads(request.read_text(encoding='utf-8'))
    target=command.get('target',history['active']-int(command['steps']))
    if target<0 or target>=len(history['entries']):raise ValueError('Brak tylu wcześniejszych zapisanych wersji.')
    command['target']=target;atomic_json(request,command)
    entry=history['entries'][target]
    checkpoint=(root/entry['checkpoint']).resolve()
    if checkpoint.parent!=(root/'snapshots').resolve():raise ValueError('Invalid checkpoint path')
    shutil.copy2(checkpoint,root/'rollback.tmp');(root/'rollback.tmp').replace(root/'accepted.pt')
    atomic_json(root/'memory.json',entry['memory']);history['active']=target;atomic_json(root/'versions.json',history)
    result={'rolled_back':True,'steps':command['steps'],'active_version':target,'mastered_teaching_rows':len(entry['memory']),'time':time.time()}
    atomic_json(root/'rollback_result.json',result)
    atomic_json(root/'status.json',result)
    request.unlink();return result
def apply_when_idle(root):
    import msvcrt
    root=Path(root);lock=(root/'learning.lock').open('a+b')
    try:
        lock.seek(0);lock.write(b'0');lock.flush();lock.seek(0)
        try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:return None
        return apply_pending(root)
    finally:lock.close()
def request_rollback(root,steps=2):
    root=Path(root)
    if steps<1:raise ValueError('Liczba cofnięć musi być dodatnia.')
    if not (root/'versions.json').exists():raise ValueError('Brak historii wersji. Zapisy powstaną po zaakceptowanych rundach nowej pętli.')
    h=json.loads((root/'versions.json').read_text(encoding='utf-8'))
    if h['active']<steps:raise ValueError(f'Dostępne cofnięcia: {h["active"]}. Do cofnięcia o {steps} potrzeba więcej zaakceptowanych zapisów.')
    if (root/'rollback_request.json').exists():raise ValueError('Poprzednie cofnięcie już czeka na bezpieczne zatrzymanie.')
    atomic_json(root/'rollback_request.json',{'steps':steps,'time':time.time()})
    (root/'STOP').write_text('STOP before rollback',encoding='utf-8')
    result=apply_when_idle(root)
    return result or {'queued':True,'steps':steps}
if __name__=='__main__':
    try:
        result=request_rollback(Path(__file__).resolve().parent,2)
        print('Cofniecie o 2 wersje czeka na zatrzymanie nauki.' if result.get('queued') else 'Cofnieto wagi i pamiec o 2 zaakceptowane wersje.')
    except (OSError,ValueError) as e:raise SystemExit(str(e))
