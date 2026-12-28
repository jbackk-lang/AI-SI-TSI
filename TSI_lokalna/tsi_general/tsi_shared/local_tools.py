"""Bindings to configured local application modules; no network access."""
from pathlib import Path
from datetime import date
import sys,json,hashlib,importlib.util
from .goal_tools import integration,math_goal

def local_handlers():
 app=Path(__file__).resolve().parents[1];config=integration();handlers={'math.goal':math_goal}
 signal_root=(app/config['signal_root']).resolve() if config.get('signal_root') else None
 if signal_root and (signal_root/'signal_analysis.py').is_file() and (signal_root/'artifacts/signal_analysis/active.json').is_file():
  cache={}
  def signal(slots):
   version=hashlib.sha256((signal_root/'artifacts/signal_analysis/active.json').read_bytes()).hexdigest()
   if 'model' not in cache or cache.get('version')!=version:
    spec=importlib.util.spec_from_file_location('_tsi_shared_signal',signal_root/'signal_analysis.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    cache['model']=module.SignalAnalysis(signal_root)
    cache['version']=version
   return cache['model'].analyze(slots['values'])
  handlers['signal.analyze']=signal
 muz_root=(app/config['muz_root']).resolve() if config.get('muz_root') else None
 if muz_root and (muz_root/'bridge.py').is_file():
  def budget(slots):
   ctx=slots['context']
   if not isinstance(ctx,dict) or not isinstance(ctx.get('records'),list) or not 1<=len(ctx['records'])<=5000:raise ValueError('Przekaż kontekst z rekordami budżetu; nie tworzę transakcji z samego opisu.')
   if str(muz_root) not in sys.path:sys.path.append(str(muz_root))
   from muz import pipeline
   from muz.adapter.csv_import import LSFRecord
   records=[]
   for row in ctx['records']:
    if type(row.get('amount_gr')) is not int or (row.get('balance_gr') is not None and type(row['balance_gr']) is not int):raise ValueError('Kwoty i salda transakcji muszą być całkowitymi groszami.')
    raw_hash=hashlib.sha256(json.dumps(row,sort_keys=True).encode()).hexdigest()
    records.append(LSFRecord(date.fromisoformat(row['date']),row['amount_gr'],row['currency'],row['counterparty'],row.get('description',''),row.get('iban_hash',''),row.get('balance_gr'),row.get('source','explicit-context'),row.get('raw_hash',raw_hash)))
   if (max(r.date for r in records)-min(r.date for r in records)).days>3660:raise ValueError('Przekaż historię z okresu do 10 lat.')
   th,sha=pipeline.load_frozen(pipeline.THRESHOLDS)
   prepared=pipeline.prepare_records(records,None,ctx.get('contracts'),th=th,th_sha=sha)
   prepared['categories']=ctx.get('categories',{});prepared['inputs']={r.source:r.raw_hash for r in records}
   spec=importlib.util.spec_from_file_location('_tsi_shared_budget_bridge',muz_root/'bridge.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
   return module.budget_task(prepared,today=date.fromisoformat(slots['today']),profile=slots['profile'],command=slots['command'])
  handlers['muz.budget']=budget
 return handlers
