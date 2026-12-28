from pathlib import Path
import json
w=Path('work/tsi-native-source/full-text-v1')
rows=[(25,.7506387134393057,5.653649806976318,79.4),(50,.7108186329404513,5.702418327331543,145.9),(75,.4067088901996613,5.691111087799072,207.0),(100,.5990987588961919,5.743654251098633,277.5),(125,.8874880952139695,5.732034206390381,334.0)]
r={'deployed':False,'stopped':True,'stop_reason':'Two consecutive logged development losses above 1.3 times the best; stopped after last logged step 125, before next checkpoint.','last_logged_step':125,'exact_final_optimizer_step_not_recorded':True,'selected_step':75,'baseline':{'dev':2.387445084253947,'retention':6.20784330368042},'history':[dict(step=s,dev_loss=d,retention_loss=t,seconds=e) for s,d,t,e in rows],'parent_frozen':True}
(w/'training-stop.json').write_text(json.dumps(r,indent=2),encoding='utf-8');print('Recorded stop and best checkpoint')
