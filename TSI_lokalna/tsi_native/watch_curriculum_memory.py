"""Track each mastered teaching response, not only the total count."""
from pathlib import Path
import json,time,shutil
import torch
R=Path(__file__).resolve().parent/'open-dialogue-2026-10-21/repair-curriculum-2026-10-22-v1'
out=R/'memory-control';out.mkdir(exist_ok=True)
mastered={};seen=0;events=[];start=time.monotonic()
while time.monotonic()-start<1500:
    try:
        state=json.loads((R/'status.json').read_text(encoding='utf-8'))
        window=state.get('window',0)
        if window>seen:
            rows=state.get('last_outputs',[])
            forgotten=[{'prompt':r['prompt'],'error':r['error'],'mastered_at':mastered[r['prompt']]} for r in rows if r['prompt'] in mastered and r['error']>.10]
            event={'window':window,'previously_mastered':len(mastered),'forgotten':forgotten,'action':'stop_and_preserve_previous_snapshot' if forgotten else 'continue'}
            events.append(event)
            if forgotten:
                (R/'STOP').write_text('Memory guard: accepted update degraded a previously mastered teaching response. See memory-control/events.json.',encoding='utf-8')
            else:
                for r in rows:
                    if r['error']==0:mastered.setdefault(r['prompt'],window)
                cp=torch.load(R/'candidate.pt',weights_only=True,map_location='cpu')
                if cp.get('window')==window:
                    shutil.copy2(R/'candidate.pt',out/'last-memory-preserving.pt')
                    (out/'snapshot.json').write_text(json.dumps({'window':window,'mastered':mastered},ensure_ascii=False,indent=2),encoding='utf-8')
            (out/'events.json').write_text(json.dumps(events,ensure_ascii=False,indent=2),encoding='utf-8')
            print(json.dumps(event,ensure_ascii=False),flush=True);seen=window
            if forgotten:break
        if state.get('running') is False:break
    except (FileNotFoundError,json.JSONDecodeError,EOFError):pass
    time.sleep(3)
