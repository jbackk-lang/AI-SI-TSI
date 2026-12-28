"""Owned, atomic snapshot queue. Only this queue's flat snapshots are removed."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import stat
import uuid
import torch


def _json(path, data):
    temporary=path.with_name(path.name+'.tmp-'+uuid.uuid4().hex)
    with temporary.open('w',encoding='utf-8') as file:
        json.dump(data,file,ensure_ascii=False,indent=2);file.flush();os.fsync(file.fileno())
    temporary.replace(path)


class SnapshotQueue:
    def __init__(self, root, queue_len=3, log=print):
        if queue_len<2:raise ValueError('Keep at least two slots for best and latest')
        self.root=Path(root).absolute();self.queue_len=queue_len;self.log=log
        self.root.mkdir(parents=True,exist_ok=True)
        if self._linked(self.root):raise ValueError('Snapshot root cannot be a link or junction')
        self.root=self.root.resolve()
        marker=self.root/'queue.json'
        if marker.exists():
            data=json.loads(marker.read_text(encoding='utf-8'))
            if data.get('format')!='tsi-owned-snapshots/1':raise ValueError('Unknown snapshot owner')
            self.owner=data['owner']
        else:
            if any(self.root.iterdir()):raise ValueError('Refusing to adopt a nonempty unowned directory')
            self.owner=uuid.uuid4().hex
            _json(marker,dict(format='tsi-owned-snapshots/1',owner=self.owner))

    @staticmethod
    def _linked(path):
        info=path.lstat()
        return path.is_symlink() or bool(getattr(info,'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT)

    @contextmanager
    def _lock(self):
        path=self.root/'writer.lock'
        with path.open('a+b') as file:
            if file.tell()==0:file.write(b'0');file.flush()
            file.seek(0)
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(file.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(file,fcntl.LOCK_EX|fcntl.LOCK_NB)
            try:yield
            finally:
                file.seek(0)
                if os.name=='nt':msvcrt.locking(file.fileno(),msvcrt.LK_UNLCK,1)
                else:fcntl.flock(file,fcntl.LOCK_UN)

    def pointers(self):
        path=self.root/'pointers.json'
        return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}

    def _metadata(self,path):
        if path.parent.resolve()!=self.root or self._linked(path) or not path.is_dir():
            raise ValueError('Snapshot outside the owned directory')
        names={p.name for p in path.iterdir()}
        if names-{'checkpoint.pt','snapshot.json'}:raise ValueError('Unexpected files: skip deletion')
        if any(self._linked(p) for p in path.iterdir()):raise ValueError('Linked snapshot content')
        meta=json.loads((path/'snapshot.json').read_text(encoding='utf-8'))
        if meta.get('owner')!=self.owner:raise ValueError('Different snapshot owner')
        return meta

    def _manage(self):
        snapshots=[];warnings=[]
        for path in self.root.iterdir():
            if not path.name.startswith('step-'):continue
            try:snapshots.append((self._metadata(path)['step'],path))
            except (ValueError,OSError,json.JSONDecodeError) as error:
                warnings.append(f'Pomijam {path.name}: {error}')
        snapshots.sort(key=lambda entry:(entry[0],entry[1].name))
        protected=set(self.pointers().values());remaining=len(snapshots);removed=[]
        # A single pass cannot loop forever when one or more files are locked.
        for _,path in snapshots:
            if remaining<=self.queue_len:break
            if path.name in protected:continue
            try:
                self._metadata(path)  # Recheck resolved scope immediately before deletion.
                for name in ('checkpoint.pt','snapshot.json'):
                    (path/name).unlink(missing_ok=True)
                path.rmdir();remaining-=1;removed.append(path.name)
            except (PermissionError,OSError,ValueError) as error:
                warnings.append(f'Nie usunięto {path.name}: {error}')
        for warning in warnings:self.log('OSTRZEŻENIE: '+warning)
        return dict(removed=removed,remaining=remaining,warnings=warnings,
                    over_limit=remaining>self.queue_len)

    def manage_snapshots(self):
        with self._lock():return self._manage()

    def pin(self,label,kind='latest'):
        """Protect an exact accepted checkpoint without duplicating its tensors."""
        if not label or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in label):
            raise ValueError('Invalid milestone label')
        if kind not in ('latest','best'):raise ValueError('Choose latest or best')
        with self._lock():
            pointers=self.pointers();name=pointers[kind];path=self.root/name
            meta=self._metadata(path)
            if hashlib.sha256((path/'checkpoint.pt').read_bytes()).hexdigest()!=meta['sha256']:
                raise ValueError('Milestone checksum mismatch')
            key='milestone-'+label
            if key in pointers and pointers[key]!=name:raise ValueError('A milestone cannot be overwritten')
            pointers[key]=name;_json(self.root/'pointers.json',pointers)
            return dict(pointer=key,snapshot=name,sha256=meta['sha256'],step=meta['step'])

    def save(self,payload,step,is_best=False):
        with self._lock():
            name=f'step-{step:08d}-{uuid.uuid4().hex[:8]}'
            temporary=self.root/('.pending-'+uuid.uuid4().hex)
            temporary.mkdir()
            target=temporary/'checkpoint.pt'
            with target.open('wb') as file:
                torch.save(payload,file);file.flush();os.fsync(file.fileno())
            checksum=hashlib.sha256(target.read_bytes()).hexdigest()
            _json(temporary/'snapshot.json',dict(owner=self.owner,step=step,sha256=checksum))
            temporary.replace(self.root/name)
            pointers=self.pointers();pointers['latest']=name
            if is_best or 'best' not in pointers:pointers['best']=name
            # Publish durable checkpoint before changing pointers or pruning anything.
            _json(self.root/'pointers.json',pointers)
            cleanup=self._manage()
            return dict(name=name,sha256=checksum,cleanup=cleanup)

    def load(self,kind='latest'):
        if kind not in ('latest','best'):raise ValueError('Unknown snapshot kind')
        with self._lock():
            name=self.pointers()[kind]
            if Path(name).name!=name:raise ValueError('Invalid snapshot pointer')
            path=self.root/name;meta=self._metadata(path)
            if hashlib.sha256((path/'checkpoint.pt').read_bytes()).hexdigest()!=meta['sha256']:
                raise ValueError('Snapshot checksum mismatch')
            return torch.load(path/'checkpoint.pt',map_location='cpu',weights_only=True)
