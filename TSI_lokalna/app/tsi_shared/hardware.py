"""Measured selection for the shared neural reader; other tools keep their devices."""
from pathlib import Path
import os,json,hashlib,platform,time,statistics,uuid

def _save(path,profile):
 path=Path(path);tmp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
 try:
  path.parent.mkdir(parents=True,exist_ok=True);tmp.write_text(json.dumps(profile,indent=2),encoding='utf-8');os.replace(tmp,path)
 except OSError:pass
 finally:
  try:tmp.unlink(missing_ok=True)
  except OSError:pass

def configure(model,path,signature):
 import torch
 requested=os.environ.get('TSI_DEVICE','auto').lower()
 if requested not in ('auto','cpu','cuda','mps'):raise ValueError('TSI_DEVICE: auto/cpu/cuda/mps.')
 available=['cpu']
 if torch.cuda.is_available():available.append('cuda')
 if hasattr(torch.backends,'mps') and torch.backends.mps.is_available():available.append('mps')
 accelerators={}
 if 'cuda' in available:
  try:accelerators['cuda']=[torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
  except RuntimeError:available.remove('cuda')
 cores=max(1,os.cpu_count() or 1)
 key=hashlib.sha256(json.dumps([signature,torch.__version__,platform.machine(),platform.processor(),cores,available,accelerators,requested,'reader-hardware-v1']).encode()).hexdigest()
 try:cached=json.loads(Path(path).read_text(encoding='utf-8'))
 except (OSError,ValueError):cached={}
 if not isinstance(cached,dict):cached={}
 if cached.get('key')==key and isinstance(cached.get('created_unix'),(int,float)) and 0<=time.time()-cached['created_unix']<86400 and cached.get('device') in available and type(cached.get('cpu_threads')) is int and 1<=cached.get('cpu_threads',0)<=min(4,cores):
  try:
   torch.set_num_threads(cached['cpu_threads']);model.to(cached['device']);model.eval();return cached
  except RuntimeError:pass
 def measure(device,threads):
  torch.set_num_threads(threads);model.to(device);model.eval()
  x=torch.tensor([[[1.,1.,1.,0.]]*16],device=device)
  def sync():
   if device=='cuda':torch.cuda.synchronize()
   elif device=='mps':torch.mps.synchronize()
  with torch.inference_mode():
   output=model(x);assert torch.isfinite(output['evidence_logits']).all();sync();times=[]
   for _ in range(7):
    start=time.perf_counter();model(x);sync();times.append((time.perf_counter()-start)*1000)
  return statistics.median(times)
 timings={};failures=[]
 for threads in sorted({1,min(2,cores),min(4,cores)}):timings['cpu:'+str(threads)]=measure('cpu',threads)
 cpu=min(timings,key=timings.get);cpu_threads=int(cpu.split(':')[1]);device='cpu';best=timings[cpu]
 for candidate in available[1:]:
  if requested not in ('auto',candidate):continue
  try:
   latency=measure(candidate,cpu_threads);timings[candidate]=latency
   if requested==candidate or latency<best*.95:device=candidate;best=latency
  except (RuntimeError,AssertionError):failures.append(candidate)
 torch.set_num_threads(cpu_threads);model.to(device);model.eval()
 profile={'key':key,'created_unix':time.time(),'accelerators':accelerators,'device':device,'cpu_threads':cpu_threads,'logical_cpus':cores,'available':available,'requested':requested,'probe_median_ms':timings,'failed_probes':failures,'scope':'Shared neural reader; fixed representative batch. Legacy H512 and exact solvers keep CPU.'}
 _save(path,profile);return profile

def fallback_cpu(model,path,profile):
 import torch
 model.to('cpu');torch.set_num_threads(profile['cpu_threads']);profile=dict(profile,device='cpu',runtime_fallback=True);_save(path,profile);return profile
