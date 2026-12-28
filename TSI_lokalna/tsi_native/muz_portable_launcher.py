from pathlib import Path
import argparse,importlib.util,json,socket,sys,os
R=Path(__file__).resolve().parent;APP=R/'app';STATE=APP/'runtime/portable-muz.json'
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--stop',action='store_true');parser.add_argument('--no-browser',action='store_true');args=parser.parse_args()
 for key in ('PYTHONPATH','PYTHONHOME'):os.environ.pop(key,None)
 os.environ.update(PYTHONNOUSERSITE='1',PYTHONUTF8='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1')
 spec=importlib.util.spec_from_file_location('muz_local_launcher',APP/'launcher.py');launcher=importlib.util.module_from_spec(spec);spec.loader.exec_module(launcher)
 saved=json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else None
 if args.stop:
  if saved and (APP/'runtime'/f"control-{saved['port']}.json").exists():launcher.stop_server(APP,saved['port'])
  else:print('Ta instancja portable nie jest uruchomiona.')
  return
 if saved and (APP/'runtime'/f"control-{saved['port']}.json").exists() and launcher.healthy(saved['port']):port=saved['port']
 else:
  port=None
  for candidate in range(8820,8840):
   try:
    with socket.socket() as probe:probe.bind(('127.0.0.1',candidate))
    port=candidate;break
   except OSError:pass
  if port is None:raise RuntimeError('Brak wolnego portu portable MUZ.')
 launcher.ensure_server(APP,port);STATE.parent.mkdir(exist_ok=True);STATE.write_text(json.dumps({'port':port}),encoding='utf-8')
 url=f'http://127.0.0.1:{port}/';print('TSI-MUZ Portable: '+url)
 if not args.no_browser:
  import webbrowser;webbrowser.open(url)
if __name__=='__main__':
 try:main()
 except Exception as error:print('Błąd uruchomienia: '+str(error));sys.exit(1)
