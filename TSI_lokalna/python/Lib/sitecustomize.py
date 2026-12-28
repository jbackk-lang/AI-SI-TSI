"""Optional verification hook, inactive in normal portable use."""
import os
if os.environ.get('TSI_PORTABLE_VERIFY_ISOLATION')=='1':
    import sys,tempfile
    from pathlib import Path
    from urllib.parse import urlsplit,unquote
    root=Path(__file__).resolve().parents[2]
    allowed=[root,Path(os.environ.get('SystemRoot','C:/Windows')).resolve(),Path(tempfile.gettempdir()).resolve()]
    def audit(event,args):
        if event not in ('open','sqlite3.connect','ctypes.dlopen','os.chdir','os.listdir','os.scandir') or not args:return
        raw=args[0]
        if not isinstance(raw,(str,bytes,os.PathLike)):return
        if isinstance(raw,bytes):raw=os.fsdecode(raw)
        raw=str(raw)
        if raw in (':memory:','',os.devnull):return
        if event=='sqlite3.connect' and raw.startswith('file:'):
            raw=unquote(urlsplit(raw).path)
            if raw.startswith('/') and len(raw)>2 and raw[2]==':':raw=raw[1:]
        if event=='ctypes.dlopen' and not Path(raw).is_absolute():return
        target=Path(raw).resolve()
        if not any(target.is_relative_to(base) for base in allowed):
            raise PermissionError('Portable verification blocked an external file: '+str(target))
    sys.addaudithook(audit)
