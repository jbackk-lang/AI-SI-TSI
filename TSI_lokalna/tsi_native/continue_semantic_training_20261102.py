"""Local bounded continuation, one trainer, complete checkpoints, no web loop.

Stops for regression, failure, two ineffective blocks, explicit STOP or bounds.
Never publishes weights and never replaces the qualified runtime itself.
"""
import argparse,ctypes,json,os,re,subprocess,time,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parent
RUNS=ROOT/'tsi_rebuild_20261028/runs'
DOC=Path('C:/Users/jback/Downloads/a/AI-SI-TSI/docs/PODGLAD_TRENINGU_TSI.md')
STATUS=ROOT/'SEMANTIC_CONTINUATION_20261102.json'
STOP=ROOT/'STOP_DICTIONARY_TRAINING_20261102'
PYTHON=(str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'python/python.exe'))

class ExistingChild:
    def __init__(self,pid,run):
        self.pid=pid;self.returncode=None;self.handle=None
        if (read(run/'status.json',{}) or {}).get('state')=='finished':self.returncode=0;return
        from ctypes import wintypes
        self.api=ctypes.WinDLL('kernel32',use_last_error=True)
        self.api.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];self.api.OpenProcess.restype=wintypes.HANDLE
        self.api.GetExitCodeProcess.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.DWORD)]
        self.api.CloseHandle.argtypes=[wintypes.HANDLE]
        self.handle=self.api.OpenProcess(0x1000,False,pid)
        if not self.handle:raise OSError(ctypes.get_last_error(),'Cannot adopt the recorded training process')
    def poll(self):
        if self.returncode is not None:return self.returncode
        code=ctypes.c_ulong()
        if not self.api.GetExitCodeProcess(self.handle,ctypes.byref(code)):raise OSError(ctypes.get_last_error(),'Cannot read trainer exit status')
        if code.value==259:return None
        self.returncode=int(code.value);self.api.CloseHandle(self.handle);self.handle=None
        return self.returncode

def read(path,default=None):
    try:return json.loads(path.read_text(encoding='utf-8'))
    except (FileNotFoundError,json.JSONDecodeError):return default

def write(path,value):
    temporary=path.with_name(path.name+'.tmp-'+uuid.uuid4().hex)
    temporary.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8');temporary.replace(path)

def report(state,run=None):
    write(STATUS,state)
    live=read(run/'live-answers.json',{}) if run else {}
    assessment=read(run/'assessment.json',{}) if run else {}
    lines=['# TSI — bieżący trening lokalny','', 'Kontynuacja lokalnej nauki TSI.', '',
        '**Stan:** '+state['state'], '',
        'Zatwierdzony rdzeń panelu: krok 5217, z wejściem definicji słownikowych. Odczyt źródłowy: 30/30; kontrola aplikacji: 10/10. Swobodna rozmowa nie osiągnęła wymaganego poziomu.', '',
        'Dalszy trening ma jedną linię najnowszych wag. Zachowuje optymalizator, stan losowania i kolejność lekcji. Osiem typów próśb ma równy udział; poprawne starsze odpowiedzi są utrwalane oddzielnie. Uczenie obejmuje też podobieństwo znaczenia różnych sformułowań tej samej prośby. Wagi treningowe nie zastępują automatycznie zatwierdzonych wag panelu.', '',
        'Przerwanie: uruchom **ZATRZYMAJ_TRENING_TSI.bat** w katalogu AI-SI-TSI. Zatrzymanie jest łagodne, z zapisem stanu.', '',
        f"Ograniczenia tej sesji: najwyżej {state.get('max_blocks',4)} bloki; do {state.get('minutes_per_block',8)} minut i {state.get('steps_per_block',48)} aktualizacji w bloku; przerwanie przy pogorszeniu, awarii albo dwóch blokach bez poprawy rzeczywistych odpowiedzi.", '',
        '**Bieżący blok:** '+str(state.get('run','—')), '',
        '**Zakończone bloki:** '+str(state.get('completed_blocks',0)), '',
        '**Aktualizacje bieżącego bloku:** '+str(live.get('updates','przygotowanie')), '']
    if state.get('focused_errors'):lines += ['**Sposób nauki:** dodatkowe uczenie czterech najtrudniejszych bajtów każdej odpowiedzi. Łatwe dalsze fragmenty nie rozcieńczają tego sygnału.','']
    if state.get('all_rehearsal'):lines += ['**Utrwalanie:** wszystkie siedem chronionych odpowiedzi jest ćwiczone w tej samej aktualizacji co nowe prośby.','']
    capacity=read(run/'model-capacity.json',{}) if run else {}
    if capacity:lines += [f"**Model treningowy:** {capacity['parameters']:,} parametrów; mnożnik FFN {capacity['ffn_multiplier']}; szerokość {capacity['width']}; kontekst {capacity['context']}.",'']
    lines += ['**Kolejność lekcji:** sformułowania każdej kategorii są przerabiane bez powtórzeń do zakończenia obiegu. Kolejka i stan losowania są zapisywane.','']
    if state.get('reason'):lines += ['**Powód zakończenia:** '+state['reason'],'']
    latest=assessment.get('after') or live
    if latest.get('outputs'):
        lines += ['## Pełne ostatnie odpowiedzi','']
        for row in latest['outputs']:
            lines += ['**Wejście:**','', '```text',row['source'].replace('```','` ` `'),'```','',
                '**TSI:**','', '```text',row['text'].replace('```','` ` `'),'```','',
                '**Ocena:** '+('poprawna' if row['exact'] else 'wymaga poprawy'),'']
    if assessment:
        lines += ['## Zakończony pomiar','',
            f"Chronione odpowiedzi: {assessment['after']['exact']}/{assessment['after']['total']}.",'',
            f"Znane typy próśb: {assessment['after_known_intents']['exact']}/{assessment['after_known_intents']['total']}.",'',
            f"Nowe sformułowania: {assessment['after_unseen']['exact']}/{assessment['after_unseen']['total']}.",'']
        for title,key in [('Znane prośby — pełne odpowiedzi','after_known_intents'),('Nowe sformułowania — pełne odpowiedzi','after_unseen')]:
            lines += ['## '+title,'']
            for row in assessment[key]['outputs']:
                lines += ['**Wejście:**','', '```text',row['source'].replace('```','` ` `'),'```','',
                    '**TSI:**','', '```text',row['text'].replace('```','` ` `'),'```','',
                    '**Ocena:** '+('poprawna' if row['exact'] else 'wymaga poprawy'),'']
    DOC.parent.mkdir(parents=True,exist_ok=True)
    temporary=DOC.with_suffix('.md.tmp')
    try:
        temporary.write_text('\n'.join(lines),encoding='utf-8');temporary.replace(DOC)
    except PermissionError:
        # Viewing a report in an editor must not interrupt the neural trainer.
        # The authoritative JSON and raw answers remain in the workspace.
        pass

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--adopt',action='store_true');parser.add_argument('--blocks',type=int,default=4);parser.add_argument('--all-intents',action='store_true')
    parser.add_argument('--focused-errors',action='store_true');parser.add_argument('--all-rehearsal',action='store_true')
    parser.add_argument('--steps',type=int,default=48);parser.add_argument('--minutes',type=int,default=8);args=parser.parse_args()
    if not 1<=args.steps<=240 or not 1<=args.minutes<=30:raise ValueError('Training bounds exceeded')
    if not 1<=args.blocks<=4:raise ValueError('Choose 1-4 bounded blocks')
    previous=read(STATUS,{}) if args.adopt else {}
    if args.adopt and (not previous.get('child_pid') or not re.fullmatch(r'dictionary-semantics-joint-20261102-\d+',previous.get('run',''))):raise RuntimeError('No recorded trainer to adopt')
    if STOP.exists():raise RuntimeError('Explicit STOP exists; no training started')
    for name in ('dictionary-semantics-training-20261102.lock','intent-contrast-training-20261102.lock','dialogue-reading-training-20261102.lock'):
        if (ROOT/name).exists() and not args.adopt:raise RuntimeError('An existing trainer lock prevents a duplicate')
    lock=ROOT/'semantic-continuation-20261102.lock'
    with lock.open('x') as handle:
        handle.write(str(os.getpid()));handle.flush()
        completed=previous.get('completed_blocks',0);stale=previous.get('unimproved_blocks',0);start=time.monotonic();current=None;adopting=args.adopt
        state=dict(state='starting',controller_pid=os.getpid(),completed_blocks=completed,max_blocks=args.blocks,all_intents_each_update=args.all_intents,focused_errors=args.focused_errors,all_rehearsal=args.all_rehearsal,steps_per_block=args.steps,minutes_per_block=args.minutes)
        try:
            report(state)
            for _ in range(completed,args.blocks):
                if STOP.exists():state.update(state='stopped',reason='Zatrzymanie użytkownika');break
                if time.monotonic()-start>3600:state.update(state='stopped',reason='Limit czasu sesji');break
                numbers=[int(p.name.rsplit('-',1)[1]) for p in RUNS.glob('dictionary-semantics-joint-20261102-*') if re.fullmatch(r'dictionary-semantics-joint-20261102-\d+',p.name)]
                name=previous['run'] if adopting else 'dictionary-semantics-joint-20261102-'+str(max(numbers,default=0)+1);current=RUNS/name
                env=dict(os.environ,TSI_SEMANTIC_RUN=name,TSI_SEMANTIC_PREFIX_WEIGHT='1',TSI_SEMANTIC_REPRESENTATION_WEIGHT='.5',TSI_SEMANTIC_STEPS=str(args.steps),TSI_SEMANTIC_MINUTES=str(args.minutes),TSI_SEMANTIC_ALL_INTENTS='1' if args.all_intents else '0',TSI_SEMANTIC_HARD_TOKEN_WEIGHT='1' if args.focused_errors else '0',TSI_SEMANTIC_ALL_REHEARSAL='1' if args.all_rehearsal else '0')
                with (ROOT/(name+'.stdout.log')).open('ab') as stdout,(ROOT/(name+'.stderr.log')).open('ab') as stderr:
                    if adopting:
                        child=ExistingChild(previous['child_pid'],current);adopting=False;state['adopted_existing_trainer']=True
                    else:child=subprocess.Popen([PYTHON,'-X','utf8','-B',str(ROOT/'train_dictionary_semantics_20261102.py')],cwd=ROOT,env=env,stdout=stdout,stderr=stderr,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                    state.update(state='training',run=name,child_pid=child.pid,completed_blocks=completed)
                    report(state,current);last_report=time.monotonic()
                    while child.poll() is None:
                        if STOP.exists() and current.exists():(current/'STOP').touch(exist_ok=True)
                        if time.monotonic()-last_report>=15:report(state,current);last_report=time.monotonic()
                        time.sleep(2)
                if child.returncode:
                    state.update(state='failed',reason='Trening zgłosił błąd; zapisano dziennik. Nie uruchamiam następnej kopii.');break
                result=read(current/'assessment.json')
                if not result:state.update(state='failed',reason='Brak pełnej oceny; wymagana diagnoza');break
                completed+=1;state['completed_blocks']=completed
                before_score=result['before_known_intents']['exact']+result['before_unseen']['exact']
                after_score=result['after_known_intents']['exact']+result['after_unseen']['exact']
                stale=0 if after_score>before_score else stale+1
                retained=result['reading']['retained']
                damaged=not retained['logic_verified'] or result['after']['exact']<result['before']['exact']-1
                damaged |= any(retained[key]['exact']<retained[key]['total']-1 for key in ('copy','fields','plan'))
                initial_reading=read(current/'baseline.json',{}).get('reading',{})
                for key in ('context','transfer'):
                    before_metric=initial_reading.get(key,{})
                    after_metric=result['reading'].get(key,{})
                    if 'exact' in before_metric and 'exact' in after_metric:
                        damaged |= after_metric['exact']<before_metric['exact']-1
                state.update(last_score=after_score,unimproved_blocks=stale)
                if damaged:state.update(state='needs_correction',reason='Pogorszenie zachowanych umiejętności; wstrzymano dalsze bloki');break
                if stale>=2:state.update(state='needs_diagnosis',reason='Dwa bloki bez poprawy pełnych odpowiedzi; wstrzymano powtarzanie');break
                if result['after_known_intents']['exact']==8 and result['after_unseen']['exact']==4 and result['after']['exact']==7:
                    state.update(state='stage_complete',reason='Zaliczony bieżący etap intencji; dalsza rozmowa wymaga szerszych prób');break
            else:state.update(state='finished',reason='Osiągnięto limit bloków sesji; zachowano ostatni stan')
            report(state,current)
            head=read(ROOT/'tsi_rebuild_20261028/LEARNING_HEAD.json',{})
            write(ROOT/'CIAGLY_TRENING_TSI.json',dict(status=state['state'],current_run=head.get('run'),training_pid=None,controller_pid=None,
                completed_blocks=completed,latest_step=head.get('step'),production_checkpoint='TSI-grounded-step-5217',production_dictionary_channels=132,
                reason=state.get('reason'),next_action='Review complete answers and continue from latest saved optimizer/RNG state. Do not restart an unchanged ineffective loop.'))
            print(json.dumps(state,ensure_ascii=False),flush=True)
        except BaseException as error:
            state.update(state='failed',reason=str(error));report(state,current);raise
        finally:handle.close();lock.unlink(missing_ok=True)

if __name__=='__main__':main()
