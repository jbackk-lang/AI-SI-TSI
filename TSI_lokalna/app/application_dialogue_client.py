"""Local application dialogue, using the configured TSI installation."""
from pathlib import Path
import atexit,hashlib,json,os,queue,subprocess,sys,threading,time

class ApplicationDialogue:
    def __init__(self,root):
        self.root=Path(root).resolve();self.process=None;self.lock=threading.RLock()
        atexit.register(self.close)

    def source_signature(self):
        configuration=json.loads((self.root/'tsi_math_service.json').read_text(encoding='utf-8'))
        source=(self.root/configuration['root']).resolve().parent
        config=json.loads((source/'config.json').read_text(encoding='utf-8'))
        paths=[source/'assistant.py',source/'gf_sentence.py',source/'working_conversation.py',source/'tools/gf_sentence/TSIJoined.pgf',source/'grounded_sentence_service.py',source/'config.json',source/'request_contract.py',source/'tsi_shared/planner.py',source/'tsi_shared/tasks.py']
        paths.extend(source/name for name in ['math_request_tools.py', 'compound_math.py', 'shared_math_intent.py', 'problem_frames.py', 'answer_resolution.py', 'context_turns.py', 'conversation_control.py', 'learned_conversation.py', 'tsi_teacher/service.py', 'tsi_teacher/knowledge_recall.py', 'tsi_teacher/evidence_gate.py', 'tsi_teacher/web_search.py', 'integrated_math/code/manager/physical_units.py', 'integrated_math/code/manager/relations.py', 'integrated_math/code/manager/reasoning_audit.py'])
        manifest=config.get('grounded_sentence',{}).get('manifest')
        if manifest:paths.append((source/manifest).resolve())
        worker=config.get('grounded_sentence',{}).get('worker')
        if worker:
            base=(source/worker).resolve().parent
            paths.extend(base/name for name in ('grounded_sentence_worker_20261101.py','native_source_commands_20261101.py','field_sentence_generator_20261101.py','source_clause_relations_20261101.py','answer_feedback_20261101.py'))
        fingerprint=hashlib.sha256()
        for path in paths:
            fingerprint.update(str(path).encode());fingerprint.update(path.read_bytes() if path.is_file() else b'MISSING')
        return fingerprint.hexdigest()

    def close(self):
        if self.process is not None:
            process=self.process;self.process=None
            if process.poll() is None:
                if process.stdin:process.stdin.close()
                try:process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.terminate()
                    try:process.wait(timeout=3)
                    except subprocess.TimeoutExpired:process.kill();process.wait(timeout=3)
            for stream in (process.stdin,process.stdout):
                if stream:stream.close()

    def request(self,operation,payload,profile,progress=None):
        with self.lock:
            signature=self.source_signature()
            if getattr(self,'loaded_signature',None)!=signature:self.close()
            if self.process is None or self.process.poll() is not None:
                self.close()
                configuration=json.loads((self.root/'tsi_math_service.json').read_text(encoding='utf-8'))
                source=(self.root/configuration['root']).resolve().parent
                if not (source/'memory_incubator_service.py').is_file():
                    raise ValueError('Brak podłączonego modułu pamięci TSI.')
                self.responses=queue.Queue();responses=self.responses
                runtime=self.root/'runtime';runtime.mkdir(exist_ok=True)
                log=open(runtime/'tsi-dialogue-worker.log','ab')
                try:
                    self.process=subprocess.Popen([sys.executable,'-X','utf8','-B',str(self.root/'application_dialogue_worker.py'),str(source),str(runtime)],
                        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,text=True,encoding='utf-8',bufsize=1,
                        env=dict(os.environ,OMP_NUM_THREADS='1',MKL_NUM_THREADS='1'),creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                finally:log.close()
                self.loaded_signature=signature
                process=self.process
                def reader():
                    try:
                        for line in process.stdout:responses.put(line)
                    finally:responses.put(None)
                threading.Thread(target=reader,daemon=True).start()
            try:
                self.process.stdin.write(json.dumps(dict(operation=operation,payload=payload,profile=profile))+'\n');self.process.stdin.flush()
                deadline=time.monotonic()+120
                while True:
                    raw=self.responses.get(timeout=max(.01,deadline-time.monotonic()))
                    if raw is None:raise ValueError('Proces rozmowy TSI zakończył pracę.')
                    result=json.loads(raw)
                    if result.get('event')=='activity':
                        if progress:progress(result.get('phase'))
                        if time.monotonic()>=deadline:raise queue.Empty()
                        continue
                    break
            except (OSError,queue.Empty,ValueError):
                self.close();raise ValueError('Nie udało się zakończyć odpowiedzi TSI; sprawdź dziennik aplikacji.') from None
            if 'error' in result:raise ValueError(result['error'])
            self.runtime_status=result['result'].get('tsi_runtime',{})
            return result['result']
