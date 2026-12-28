"""Windows portable launcher; only starts/stops its own identified server."""
from pathlib import Path
import argparse,json,os,secrets,sys,threading,urllib.request,webbrowser
ROOT=Path(__file__).resolve().parent
APP=ROOT/'app'
STATE=APP/'runtime/portable-instance.json'

def request(url,body=None):
    with urllib.request.urlopen(urllib.request.Request(url,data=None if body is None else json.dumps(body).encode(),headers={'Content-Type':'application/json'}),timeout=5) as response:return json.load(response)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--stop',action='store_true');parser.add_argument('--no-browser',action='store_true');parser.add_argument('--port',type=int);args=parser.parse_args()
    if args.stop:
        if not STATE.is_file():print('Portable is not running / Portable nie jest uruchomiony.');return
        saved=json.loads(STATE.read_text(encoding='utf-8'));url=f"http://127.0.0.1:{saved['port']}"
        try:
            health=request(url+'/api/portable-health')
            if health.get('app_id')!='tsi-math-portable' or health.get('instance')!=saved['instance']:raise ValueError('Different server; refusing shutdown')
            request(url+'/api/portable-stop',{'token':saved['token']});print('Portable stopped / Portable zatrzymany.')
        except (OSError,ValueError) as e:print('Portable stop: '+str(e))
        return
    if not (APP/'dashboard_server.py').is_file():raise SystemExit('Place this launcher beside the app and python folders.')
    if STATE.is_file():
        try:
            previous=json.loads(STATE.read_text(encoding='utf-8'));url=f"http://127.0.0.1:{previous['port']}"
            health=request(url+'/api/portable-health')
            if health.get('app_id')=='tsi-math-portable' and health.get('instance')==previous['instance']:
                print('Already running / Juz dziala: '+url,flush=True)
                if not args.no_browser:webbrowser.open(url)
                return
        except (OSError,ValueError,KeyError):pass
    for key in ['PYTHONPATH','PYTHONHOME']:os.environ.pop(key,None)
    os.environ.update(PYTHONNOUSERSITE='1',PYTHONUTF8='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',HF_HUB_DISABLE_TELEMETRY='1',TSI_WORKER_TIMEOUT='90',MPLCONFIGDIR=str(APP/'runtime/matplotlib'),HF_HOME=str(APP/'runtime/hf-cache'))
    sys.path.insert(0,str(APP));os.chdir(APP)
    import dashboard_server as dashboard
    token=secrets.token_urlsafe(32);instance=secrets.token_hex(16)
    class Handler(dashboard.Handler):
        def do_GET(self):
            if self.path=='/api/portable-health':return self.respond(200,{'app_id':'tsi-math-portable','instance':instance})
            return super().do_GET()
        def do_POST(self):
            if self.path!='/api/portable-stop':return super().do_POST()
            try:
                if self.headers.get('Origin') not in (None,f'http://127.0.0.1:{self.server.server_port}'):return self.respond(403,{'error':'Origin rejected'})
                size=int(self.headers.get('Content-Length','0'))
                if not 0<size<2048:raise ValueError('Invalid body')
                value=json.loads(self.rfile.read(size))
                if not secrets.compare_digest(value.get('token',''),token):return self.respond(403,{'error':'Invalid token'})
                self.respond(200,{'stopped':True});threading.Thread(target=self.server.shutdown,daemon=True).start()
            except (ValueError,TypeError):self.respond(400,{'error':'Invalid stop request'})
    class Server(dashboard.ThreadingHTTPServer):allow_reuse_address=False
    server=None
    for port in ([args.port] if args.port else range(8797,8818)):
        try:server=Server(('127.0.0.1',port),Handler);break
        except OSError:
            if args.port:raise
    if server is None:raise SystemExit('No free portable port in 8797–8817.')
    STATE.parent.mkdir(parents=True,exist_ok=True);STATE.write_text(json.dumps({'port':server.server_port,'instance':instance,'token':token}),encoding='utf-8')
    url=f'http://127.0.0.1:{server.server_port}/'
    print('TSI Portable: '+url,flush=True);print('Keep this window open. Ctrl+C or ZATRZYMAJ.bat stops this portable instance.',flush=True)
    if not args.no_browser:threading.Timer(.5,lambda:webbrowser.open(url)).start()
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:
        server.server_close()
        if STATE.is_file() and json.loads(STATE.read_text(encoding='utf-8')).get('instance')==instance:STATE.unlink()

if __name__=='__main__':main()
