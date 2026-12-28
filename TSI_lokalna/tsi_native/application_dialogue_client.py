"""Local application dialogue, using the configured TSI installation."""
from pathlib import Path
import atexit,json,os,queue,subprocess,sys,threading

class ApplicationDialogue:
    def __init__(self,root):
        self.root=Path(root).resolve();self.process=None;self.lock=threading.RLock()
        atexit.register(self.close)

    def close(self):
        if self.process is not None:
            process=self.process;self.process=None
            if process.poll() is None:
                process.terminate()
                try:process.wait(timeout=3)
                except subprocess.TimeoutExpired:process.kill();process.wait()
            for stream in (process.stdin,process.stdout):
                if stream:stream.close()

    def request(self,operation,payload,profile):
        with self.lock:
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
                process=self.process
                def reader():
                    try:
                        for line in process.stdout:responses.put(line)
                    finally:responses.put(None)
                threading.Thread(target=reader,daemon=True).start()
            try:
                self.process.stdin.write(json.dumps(dict(operation=operation,payload=payload,profile=profile))+'\n');self.process.stdin.flush()
                raw=self.responses.get(timeout=120)
                if raw is None:raise ValueError('Proces rozmowy TSI zakończył pracę.')
                result=json.loads(raw)
            except (OSError,queue.Empty,ValueError):
                self.close();raise ValueError('Nie udało się zakończyć odpowiedzi TSI; sprawdź dziennik aplikacji.') from None
            if 'error' in result:raise ValueError(result['error'])
            return result['result']
