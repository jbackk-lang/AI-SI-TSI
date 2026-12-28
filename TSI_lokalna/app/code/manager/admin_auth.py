"""Local password gate for the correction panel and its APIs."""
from pathlib import Path
import hashlib,hmac,json,os,secrets,threading,time
from http.cookies import SimpleCookie,CookieError

class AdminAuth:
 def __init__(self,path,clock=time.monotonic):
  self.path=Path(path);self.clock=clock;self.lock=threading.RLock();self.sessions={};self.failures=[]
 def configured(self):return self.path.exists()
 def _password(self,value):
  if not isinstance(value,str) or not 10<=len(value)<=128:raise ValueError('Hasło musi mieć od 10 do 128 znaków.')
  return value.encode('utf-8')
 def _hash(self,password,salt):return hashlib.scrypt(password,salt=salt,n=16384,r=8,p=1,maxmem=64*1024*1024,dklen=32)
 def _read(self):
  cfg=json.loads(self.path.read_text(encoding='utf-8'))
  if cfg.get('algorithm')!='scrypt' or len(bytes.fromhex(cfg['salt']))!=16 or len(bytes.fromhex(cfg['hash']))!=32:raise ValueError('Plik zabezpieczenia jest nieprawidłowy.')
  return cfg
 def authenticated(self,cookie):
  try:
   if len(cookie or '')>4096:return False
   jar=SimpleCookie();jar.load(cookie or '');token=jar['tsi_admin'].value
  except (KeyError,ValueError,CookieError):return False
  with self.lock:
   now=self.clock();self.sessions={k:v for k,v in self.sessions.items() if now-v<1800};ident=hashlib.sha256(token.encode()).hexdigest()
   if ident not in self.sessions:return False
   return True
 def login(self,password,setup=False):
  with self.lock:
   now=self.clock();self.failures=[t for t in self.failures if now-t<60]
   if len(self.failures)>=5:raise ValueError('Zbyt wiele prób. Spróbuj ponownie za minutę.')
   raw=self._password(password)
   if setup:
    if self.configured():raise ValueError('Hasło zostało już ustawione.')
    salt=secrets.token_bytes(16);cfg={'algorithm':'scrypt','salt':salt.hex(),'hash':self._hash(raw,salt).hex()}
    self.path.parent.mkdir(parents=True,exist_ok=True)
    with self.path.open('x',encoding='utf-8') as file:json.dump(cfg,file)
   else:
    if not self.configured():raise ValueError('Najpierw ustaw hasło panelu.')
    cfg=self._read()
    if not hmac.compare_digest(self._hash(raw,bytes.fromhex(cfg['salt'])),bytes.fromhex(cfg['hash'])):
     self.failures.append(now);raise ValueError('Nieprawidłowe hasło.')
   self.failures=[];token=secrets.token_urlsafe(32)
   if len(self.sessions)>=8:self.sessions.pop(min(self.sessions,key=self.sessions.get))
   self.sessions[hashlib.sha256(token.encode()).hexdigest()]=now
   return 'tsi_admin='+token+'; HttpOnly; SameSite=Strict; Path=/; Max-Age=1800'
 def logout(self,cookie):
  try:jar=SimpleCookie();jar.load(cookie or '');ident=hashlib.sha256(jar['tsi_admin'].value.encode()).hexdigest()
  except (KeyError,ValueError,CookieError):ident=None
  with self.lock:self.sessions.pop(ident,None)
  return 'tsi_admin=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0'

def protected(path,data):
 if path=='/api/vocabulary' and data.get('action')=='teach':return True
 return path=='/api/foundations' and str(data.get('action','')).startswith(('lesson_','learning_','memory_'))

def login_page(configured):
 title='Odblokuj panel poprawek' if configured else 'Ustaw hasło panelu poprawek'
 action='login' if configured else 'setup'
 repeat='' if configured else '<label>Powtórz hasło<input id="repeat" type="password" required minlength="10" maxlength="128" autocomplete="new-password"></label>'
 return ('''<!doctype html><html lang="pl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>TSI — panel poprawek</title><style>body{font:16px/1.6 Segoe UI,sans-serif;background:#edf2f4;color:#193336;margin:0;padding:24px}main{max-width:480px;margin:8vh auto;background:white;padding:30px;border:1px solid #dce5e6;border-radius:16px}input,button{font:inherit;padding:12px;box-sizing:border-box;width:100%;margin:8px 0 18px}button{background:#187357;color:white;border:0;border-radius:8px}label{display:block}a{color:#187357}</style><main><h1>'''+title+'''</h1><p>Hasło chroni bank poprawek i ustawienia nauki. Zwykłe obliczenia nie wymagają logowania.</p><form id="auth"><label>Hasło<input id="password" type="password" required minlength="10" maxlength="128" autocomplete="'''+('current-password' if configured else 'new-password')+'''"></label>'''+repeat+'''<button>'''+('Odblokuj' if configured else 'Ustaw hasło')+'''</button><p id="feedback" role="alert"></p></form><a href="/">Wróć do obliczeń</a></main><script>document.getElementById('auth').onsubmit=async e=>{e.preventDefault();const p=document.getElementById('password').value,r=document.getElementById('repeat'),f=document.getElementById('feedback'),button=e.target.querySelector('button');if(r&&r.value!==p){f.textContent='Hasła różnią się.';return;}button.disabled=true;try{const response=await fetch('/api/admin/'''+action+'''',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({password:p})}),result=await response.json();if(!response.ok)throw Error(result.error);location.replace('/lekcje');}catch(error){f.textContent=error.message;}finally{button.disabled=false;}};</script><script src="/bridge.js"></script></html>''').encode('utf-8')
