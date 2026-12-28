"""Two isolated local servers: unchanged coordinator and incubator coordinator."""
from pathlib import Path
import importlib.util,json,sys,threading,time
W=Path(__file__).resolve().parent;APP=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general')));M=W/'incubator-20261024-v1/app'
sys.path.append(str(APP))
from store import Store
from memory_incubator_service import MemoryIncubatorService
R=W/'incubator-20261024-v1/preview';R.mkdir(exist_ok=True)
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);sys.modules[name]=module;spec.loader.exec_module(module);return module
original=load('_incubator_baseline',APP/'assistant.py')
candidate=load('_incubator_candidate',M/'assistant.py')
original.Store=lambda path:Store(R/'baseline-state.sqlite')
candidate.Store=lambda path:Store(R/'candidate-state.sqlite')
class Baseline(original.Assistant):
 def __init__(self,root):super().__init__(APP)
 def handle(self,data,session='local',memory_profile=None):return super().handle(data,session)
 def incubator(self):
  if not hasattr(self,'_memory_incubator'):
   self._memory_incubator=MemoryIncubatorService(self,R/'baseline-incubator.sqlite');self._memory_incubator.enabled=False
  return self._memory_incubator
class Candidate(candidate.Assistant):
 def __init__(self,root):
  super().__init__(APP);self._memory_incubator=MemoryIncubatorService(self,R/'candidate-incubator.sqlite')
server=load('_incubator_server',M/'server.py');servers=[];threads=[];metadata=[]
for port,kind,cls in [(8870,'baseline',Baseline),(8871,'candidate',Candidate)]:
 started=time.perf_counter();server.Assistant=cls;instance=server.make_server(port,M,cookie_prefix='tsi_incubator_'+kind)
 metadata.append(dict(kind=kind,startup_ms=round((time.perf_counter()-started)*1000,3),**instance.instance))
 servers.append(instance);thread=threading.Thread(target=instance.serve_forever,daemon=True);thread.start();threads.append(thread)
(R/'instances.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
print(json.dumps(dict(ports=[8870,8871],test_databases_isolated=True)),flush=True)
try:
 while any(thread.is_alive() for thread in threads):time.sleep(.2)
finally:
 for instance in servers:instance.shutdown();instance.server_close()
