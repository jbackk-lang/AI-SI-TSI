import json,os,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).parent
SCRIPT=Path('C:/Users/jback/Downloads/a/AI-SI-TSI/podglad_tsi_live.ps1')

def main():
    sample=json.loads((ROOT/'tsi_rebuild_20261028/runs/dialogue-foundation-joint-20261101-6/assessment.json').read_text(encoding='utf-8'))['responses']
    with tempfile.TemporaryDirectory(prefix='view-sync-',dir=ROOT) as folder:
        root=Path(folder);assert root.resolve().is_relative_to(ROOT.resolve())
        run=root/'runs/dialogue-foundation-joint-20990101-1';run.mkdir(parents=True)
        def put(name,value):(run/name).write_text(json.dumps(value,ensure_ascii=False),encoding='utf-8')
        put('status.json',dict(state='training',absolute_step=30,updates=30))
        put('process.json',dict(pid=os.getpid()))
        put('live-answers.json',dict(sample,evaluation_id='old',step=0))
        def view():
            p=subprocess.run(['powershell.exe','-NoLogo','-NoProfile','-ExecutionPolicy','Bypass','-File',str(SCRIPT),'-Root',str(root),'-Once'],capture_output=True,text=True,encoding='utf-8',timeout=30)
            assert p.returncode==0,p.stderr
            return p.stdout
        put('evaluation.json',dict(state='running',evaluation_id='new',step=30))
        pending=view();assert 'ANALIZA NOWEJ PRÓBKI' in pending and 'TSI - PEŁNA SUROWA ODPOWIEDŹ:' not in pending
        put('evaluation.json',dict(state='complete',evaluation_id='new',step=30))
        mismatch=view();assert 'TSI - PEŁNA SUROWA ODPOWIEDŹ:' not in mismatch
        put('live-answers.json',dict(sample,evaluation_id='new',step=30))
        complete=view();assert complete.count('TSI - PEŁNA SUROWA ODPOWIEDŹ:')==8
    print('Pending and mismatched samples hidden; all eight complete synchronized responses shown.')

if __name__=='__main__':main()
