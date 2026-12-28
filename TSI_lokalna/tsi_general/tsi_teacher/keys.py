import ctypes,os
from ctypes import wintypes
from pathlib import Path
class Blob(ctypes.Structure):_fields_=[('size',wintypes.DWORD),('data',ctypes.POINTER(ctypes.c_ubyte))]
def crypt(data,decrypt=False):
 if os.name!='nt':raise ValueError('Encrypted key storage requires Windows; use provider environment variable elsewhere')
 buffer=ctypes.create_string_buffer(data);source=Blob(len(data),ctypes.cast(buffer,ctypes.POINTER(ctypes.c_ubyte)));target=Blob()
 api=ctypes.windll.crypt32.CryptUnprotectData if decrypt else ctypes.windll.crypt32.CryptProtectData
 api.argtypes=[ctypes.POINTER(Blob),ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,ctypes.c_void_p,wintypes.DWORD,ctypes.POINTER(Blob)];api.restype=wintypes.BOOL
 if not api(ctypes.byref(source),None,None,None,None,1,ctypes.byref(target)):raise ValueError('Windows could not protect or read this key')
 try:return ctypes.string_at(target.data,target.size)
 finally:
  ctypes.windll.kernel32.LocalFree.argtypes=[ctypes.c_void_p];ctypes.windll.kernel32.LocalFree(ctypes.cast(target.data,ctypes.c_void_p))
ENV={'gemini':'GEMINI_API_KEY','openai':'OPENAI_API_KEY','anthropic':'ANTHROPIC_API_KEY'}
class Keys:
 def __init__(self,folder):self.folder=Path(folder)
 def path(self,provider):
  if provider not in ENV:raise ValueError('Unknown provider')
  return self.folder/(provider+'.dpapi')
 def save(self,provider,key):
  if not isinstance(key,str) or not 8<=len(key.strip())<=1000:raise ValueError('Invalid API key length')
  encrypted=crypt(key.strip().encode());self.folder.mkdir(parents=True,exist_ok=True);target=self.path(provider);temporary=target.with_suffix('.tmp');temporary.write_bytes(encrypted);temporary.replace(target)
 def get(self,provider):
  path=self.path(provider)
  if path.exists():return crypt(path.read_bytes(),True).decode()
  return os.environ.get(ENV[provider],'').strip()
 def present(self,provider):return self.path(provider).is_file() or bool(os.environ.get(ENV[provider],''))
 def clear(self,provider):self.path(provider).unlink(missing_ok=True)
