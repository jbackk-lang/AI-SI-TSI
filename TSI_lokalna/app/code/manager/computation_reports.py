"""Portable, replayable computation records. Hashes detect edits, not authorship or mathematical truth."""
from pathlib import Path
from datetime import datetime,timezone
import hashlib,json,platform,subprocess,sys

ROOT=Path(__file__).resolve().parents[2]
SCHEMA='tsi.computation-report/1'
MAX_BYTES=2_000_000

def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')
def digest(value):return hashlib.sha256(canonical(value)).hexdigest()

def engine():
    import sympy
    files=list((ROOT/'code/manager').glob('*.py'))+[ROOT/'dashboard_server.py',ROOT/'code/tsi_core/manager_math.py']
    files += [ROOT/'code/manager/active_manager.json',ROOT/'code/manager/active_language_writer.json',ROOT/'code/tsi_core/active_system.json',ROOT/'code/manager/geometry_relation_artifacts/model.json']
    files += [p for p in (ROOT/'code/tsi_universal').rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    files += [p for p in (ROOT/'tsi_shared').rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    files += [ROOT/'tsi_modules.json',ROOT/'code/tsi_core/system.py']
    sources={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files) if p.is_file()}
    runtime={'python':platform.python_version(),'sympy':sympy.__version__}
    return {'fingerprint':digest({'sources':sources,'runtime':runtime}),'runtime':runtime,'scope':'Kod narzędzi, deklaracja aktywnego modelu, model relacji geometrii i wersje Python/SymPy. Nie jest to audyt wszystkich zależności ani podpis autora.'}

def clean(value):
    # Session-specific lesson IDs are not part of the mathematical answer.
    if isinstance(value,dict):
        if value.get('schema')=='tsi.workflow_state/1':value={k:v for k,v in value.items() if k not in ('runs','executions','history','integrity')}
        return {k:clean(v) for k,v in value.items() if k not in ('lesson_case','_report')}
    if isinstance(value,list):return [clean(v) for v in value]
    return value

def request_check(kind,request):
    if kind not in ('story','academic','language_bridge'):raise ValueError('Raport obsługuje zadania tekstowe i narzędzia akademickie.')
    if not isinstance(request,dict) or len(canonical(request))>16384:raise ValueError('Nieprawidłowe dane wejściowe raportu.')
    if kind in ('story','language_bridge'):
        allowed={'description','task_context','response_language'} if kind=='language_bridge' else {'description'}
        if 'description' not in request or set(request)-allowed or not isinstance(request['description'],str) or not 1<=len(request['description'])<=1000:raise ValueError('Raport zadania wymaga treści do 1000 znaków.')
        if 'task_context' in request and not isinstance(request['task_context'],dict):raise ValueError('Kontekst musi być obiektem danych.')
        if 'response_language' in request and request['response_language'] not in ('pl','en'):raise ValueError('Nieobsługiwany język.')
    else:
        from input_validation import validate
        validate(request)

def create(kind,request,result):
    request_check(kind,request)
    payload={'schema':SCHEMA,'created_utc':datetime.now(timezone.utc).isoformat(),'kind':kind,'request':request,'result':clean(result),'engine':engine(),
      'scope':'Zapis wejścia i wyniku. Ponowne obliczenie sprawdza odtwarzalność, nie niezależną poprawność interpretacji lub dowodu.'}
    report={'payload':payload,'sha256':digest(payload)}
    if len(canonical(report))>MAX_BYTES:raise ValueError('Raport przekracza limit 2 MB.')
    return report

def replay(kind,request):
    request_check(kind,request)
    worker="""import sys,json,tempfile
from pathlib import Path
sys.path.insert(0,sys.argv[1])
data=json.load(sys.stdin)
if data['kind'] in ('story','language_bridge'):
 from native_reader import read
 native=read(data['request'])
 if native is not None:
  print(json.dumps(native,ensure_ascii=True,allow_nan=False));sys.exit(0)
if data['kind']=='language_bridge':
 import torch
 torch.set_num_threads(1)
 from language_solver_bridge import LanguageSolverBridge
 result=dict(LanguageSolverBridge().run(data['request']['description']),task_kind='language_solver_bridge')
elif data['kind']=='story':
 from text_model import run_story
 with tempfile.TemporaryDirectory() as directory: result=run_story(data['request']['description'],Path(directory))
else:
 from academic import run
 result=run(data['request'])
print(json.dumps(result,ensure_ascii=True,allow_nan=False))
"""
    run=subprocess.run([sys.executable,'-B','-c',worker,str(ROOT/'code/manager')],input=json.dumps({'kind':kind,'request':request}),text=True,encoding='utf-8',capture_output=True,timeout=60,cwd=ROOT/'code/manager')
    if run.returncode:raise ValueError('Nie udało się ponownie obliczyć raportu. Sprawdź dostępność modeli i zależności.')
    return json.loads(run.stdout)

def verify(report,recompute=replay):
    if not isinstance(report,dict) or set(report)!={'payload','sha256'} or len(canonical(report))>MAX_BYTES:raise ValueError('Nieprawidłowy format lub rozmiar raportu.')
    p=report['payload']
    if not isinstance(p,dict) or p.get('schema')!=SCHEMA:raise ValueError('Nieobsługiwana wersja raportu.')
    if digest(p)!=report['sha256']:return {'status':'modified','replayed':False,'message':'Zawartość raportu nie zgadza się z sumą kontrolną.'}
    request_check(p.get('kind'),p.get('request'))
    current=engine()
    if p.get('engine')!=current:return {'status':'engine_changed','replayed':False,'message':'Wersja kodu lub środowiska różni się od zapisanej. Zgodność wyniku nie została sprawdzona.'}
    try:actual=clean(recompute(p['kind'],p['request']))
    except subprocess.TimeoutExpired:return {'status':'timeout','replayed':False,'message':'Ponowne obliczenie przekroczyło 60 sekund.'}
    matches=digest(actual)==digest(p.get('result'))
    return {'status':'reproduced' if matches else 'result_changed','replayed':True,'result_matches':matches,'message':'Wynik został ponownie obliczony i jest zgodny z raportem.' if matches else 'Ponowne obliczenie dało inny wynik. Raport nie został potwierdzony.',
      'scope':'Zgodność nie oznacza niezależnego dowodu matematycznego ani poprawności odczytania dowolnej treści.'}

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description='Ponowne sprawdzenie lokalnego raportu TSI.');parser.add_argument('report',type=Path);args=parser.parse_args()
    try:
        if args.report.stat().st_size>MAX_BYTES:raise ValueError('Plik przekracza limit 2 MB.')
        result=verify(json.loads(args.report.read_text(encoding='utf-8-sig')));print(json.dumps(result,ensure_ascii=False,indent=2));sys.exit(0 if result['status']=='reproduced' else 1)
    except (ValueError,OSError) as error:print(str(error),file=sys.stderr);sys.exit(2)
