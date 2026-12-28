import bisect,hashlib,io
from pathlib import Path

class SplitWriter(io.RawIOBase):
    def __init__(self,base,limit=900*1024**2):
        self.base=Path(base);self.limit=limit;self.position=0;self.part=None;self.part_size=0;self.parts=[]
    def writable(self):return True
    def seekable(self):return False
    def tell(self):return self.position
    def _finish(self):
        if self.part:
            self.part.flush();self.part.close()
            self.parts.append(dict(name=self.part_path.name,bytes=self.part_size,sha256=self.digest.hexdigest()))
            self.part=None
    def write(self,data):
        data=memoryview(data);length=len(data)
        while data:
            if self.part is None:
                self.part_path=Path(str(self.base)+f'.{len(self.parts)+1:03d}')
                self.part=self.part_path.open('xb');self.part_size=0;self.digest=hashlib.sha256()
            n=min(len(data),self.limit-self.part_size);chunk=data[:n]
            self.part.write(chunk);self.digest.update(chunk);self.part_size+=n;self.position+=n;data=data[n:]
            if self.part_size==self.limit:self._finish()
        return length
    def flush(self):
        if self.part:self.part.flush()
    def close(self):
        if not self.closed:self._finish()
        super().close()

class SplitReader(io.RawIOBase):
    def __init__(self,parts):
        self.paths=[Path(p) for p in parts];self.sizes=[p.stat().st_size for p in self.paths]
        self.starts=[];total=0
        for size in self.sizes:self.starts.append(total);total+=size
        self.total=total;self.position=0
    def readable(self):return True
    def seekable(self):return True
    def tell(self):return self.position
    def seek(self,offset,whence=0):
        p=offset if whence==0 else self.position+offset if whence==1 else self.total+offset
        if p<0:raise ValueError('Negative position')
        self.position=p;return p
    def read(self,n=-1):
        n=min(self.total-self.position,n if n>=0 else self.total)
        result=[]
        while n>0:
            index=bisect.bisect_right(self.starts,self.position)-1
            local=self.position-self.starts[index];take=min(n,self.sizes[index]-local)
            with self.paths[index].open('rb') as f:f.seek(local);chunk=f.read(take)
            if not chunk:raise IOError('Incomplete archive part')
            result.append(chunk);self.position+=len(chunk);n-=len(chunk)
        return b''.join(result)
