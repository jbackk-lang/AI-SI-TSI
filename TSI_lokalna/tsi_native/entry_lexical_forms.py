"""Full offline inflection relations for neural entry-address inputs."""
from pathlib import Path
from functools import lru_cache
import itertools,sqlite3,unicodedata,threading

class EntryLexicalForms:
    def __init__(self,path):
        self.path=Path(path).resolve()
        self.connection=sqlite3.connect(self.path.as_uri()+'?mode=ro',uri=True,check_same_thread=False)
        self.lock=threading.RLock()
    @lru_cache(maxsize=8192)
    def alternatives(self,word):
        surface=unicodedata.normalize('NFC',word).casefold()
        with self.lock:
            rows=self.connection.execute('SELECT DISTINCT lemma FROM forms WHERE form=?',(surface,)).fetchall()
        return tuple(sorted({surface,*(r[0] for r in rows)}))
    def phrases(self,words):
        alternatives=[self.alternatives(w) for w in words]
        count=1
        for options in alternatives:count*=len(options)
        if count>4096:raise ValueError('Too many morphological alternatives; clarification needed')
        return tuple(' '.join(parts) for parts in itertools.product(*alternatives))

def install_lexical_forms(runtime,path):
    runtime.encoders._entry_lexical_forms=EntryLexicalForms(path)
    return runtime
