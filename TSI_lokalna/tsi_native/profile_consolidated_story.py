from pathlib import Path
import sys,time,json,cProfile,pstats,io,subprocess
W=Path(__file__).resolve().parent;root=Path((str(__import__('pathlib').Path(__file__).resolve().parents[1] / 'tsi_general/integrated_math')));sys.path.insert(0,str(root))
events=[];original=subprocess.run
def timed(*args,**kwargs):
 start=time.monotonic()
 try:return original(*args,**kwargs)
 finally:
  row=dict(stage='subprocess',command=str(args[0])[:220],seconds=time.monotonic()-start);events.append(row);print(json.dumps(row),flush=True)
subprocess.run=timed
start=time.monotonic();import backend
events.append(dict(stage='backend_import',seconds=time.monotonic()-start))
profile=cProfile.Profile();profile.enable();start=time.monotonic()
try:
 result=backend.story({'description':'Dwie liczby mają sumę 13 i iloczyn 40.'});assert sorted(result['algebraic_roots'])==['5','8']
finally:
 profile.disable();events.append(dict(stage='story_total',seconds=time.monotonic()-start))
 stream=io.StringIO();pstats.Stats(profile,stream=stream).sort_stats('cumulative').print_stats(35)
 (W/'story-performance-before.txt').write_text(stream.getvalue(),encoding='utf-8');(W/'story-performance-before.json').write_text(json.dumps(events,indent=2),encoding='utf-8')
 print(json.dumps(events),flush=True)
