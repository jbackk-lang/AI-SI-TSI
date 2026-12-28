import os,json
from pathlib import Path
W=Path(__file__).resolve().parent
root=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')))
exclude={'.git','__pycache__','.pytest_cache','training','backups','runtime','tests','archiwum','archive','.venv','venv'}
total=count=0;errors=[]
for folder,dirs,files in os.walk(root,followlinks=False,onerror=lambda error:errors.append(type(error).__name__)):
    dirs[:]=[name for name in dirs if name not in exclude and not (Path(folder)/name).is_symlink()]
    for name in files:
        path=Path(folder)/name
        if path.is_symlink():continue
        try:total+=path.stat().st_size;count+=1
        except OSError as error:errors.append(type(error).__name__)
if errors:raise RuntimeError('Incomplete application measurement: '+str(errors))
result={'date':'2026-10-23','application_files':count,'application_bytes':total,'application_MB':total/1000000,
        'application_exclusions':sorted(exclude),'environment_included':False,
        'new_research_weights_stored_separately':True,'read_errors':0}
(W/'application-size-20261023.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
