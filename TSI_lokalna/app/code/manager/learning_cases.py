"""Confirmed correction bank; corrections feed a separately gated, local training cycle."""
import hashlib,json,re,sqlite3,os
from pathlib import Path

class LessonBook:
    def __init__(self,path):
        path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS cases (id TEXT PRIMARY KEY,text TEXT NOT NULL,status TEXT NOT NULL,expected TEXT,reason TEXT,split TEXT,diagnostic TEXT,seen INTEGER NOT NULL DEFAULT 1)')
        self.db.commit()
    def close(self):self.db.close()
    def add(self,text,expected=None,reason=None,confirmed=False,diagnostic=None):
        if not isinstance(text,str) or not 1<=len(text.strip())<=512:raise ValueError('Podaj treść do 512 znaków.')
        key=hashlib.sha256(re.sub(r'\s+',' ',text.strip()).casefold().encode()).hexdigest()[:24]
        status='pending';normalized=None
        if expected is not None:
            if confirmed is not True:raise ValueError('Potwierdź znaczenie poprawki.')
            if not isinstance(reason,str) or not 3<=len(reason.strip())<=1000:raise ValueError('Wyjaśnij, co poprawiasz.')
            from semantic_matrix import expression_matrix,evaluate
            reference=evaluate(expression_matrix(expected));normalized=reference['expression'];status='confirmed'
        old=self.db.execute('SELECT expected,status FROM cases WHERE id=?',(key,)).fetchone()
        if old and old[1]!='withdrawn' and old[0] is not None and normalized is not None and old[0]!=normalized:raise ValueError('Ta treść ma już inną potwierdzoną interpretację. Rozstrzygnij sprzeczność; nowej wersji nie dopisano.')
        with self.db:
            if old:
                self.db.execute('UPDATE cases SET seen=seen+1 WHERE id=?',(key,))
                if normalized is not None:self.db.execute('UPDATE cases SET expected=?,reason=?,status=? WHERE id=?',(normalized,reason.strip(),status,key))
            else:self.db.execute('INSERT INTO cases(id,text,status,expected,reason,diagnostic) VALUES(?,?,?,?,?,?)',(key,text.strip(),status,normalized,reason.strip() if reason else None,json.dumps(diagnostic,ensure_ascii=False)))
        return self.get(key)
    def get(self,key):
        self.db.row_factory=sqlite3.Row
        row=self.db.execute('SELECT * FROM cases WHERE id=?',(key,)).fetchone()
        if row is None:raise ValueError('Nie ma takiego przykładu.')
        return dict(row)
    def assign(self,key,split):
        if split not in ('training','holdout'):raise ValueError('Wybierz lekcję albo odłożony sprawdzian.')
        row=self.get(key)
        if row['status']!='confirmed':raise ValueError('Najpierw potrzebna jest potwierdzona poprawka.')
        if row['split'] and row['split']!=split:raise ValueError('Przykład ma już przydział; nie wolno przenieść go między lekcją a sprawdzianem.')
        with self.db:self.db.execute('UPDATE cases SET split=? WHERE id=?',(split,key))
        return self.get(key)
    def list(self):
        self.db.row_factory=sqlite3.Row
        return [dict(row) for row in self.db.execute('SELECT * FROM cases ORDER BY rowid DESC LIMIT 200')]
    def export(self,split):
        if split not in ('training','holdout'):raise ValueError('Nieprawidłowy podział.')
        self.db.row_factory=sqlite3.Row
        rows=[dict(row) for row in self.db.execute('SELECT id,text,expected,reason FROM cases WHERE status=? AND split=? ORDER BY id',('confirmed',split))]
        return {'schema':'tsi.confirmed_cases/1','split':split,'cases':rows,'weights_changed':False,
                'scope':'Znaczenie potwierdził użytkownik, narzędzie sprawdziło zapis wyrażenia. Rozdzielenie obejmuje identyczne treści, nie wszystkie możliwe parafrazy.'}

def run(request,path=None):
    book=LessonBook(path or os.environ.get('TSI_LESSON_BOOK') or Path(__file__).resolve().parents[2]/'runtime/matrix_lessons.sqlite')
    note=None
    try:
        action=request.get('action')
        if action=='lesson_add':result=book.add(request.get('text'),request.get('expected'),request.get('reason'),request.get('confirmed') is True)
        elif action=='lesson_assign':result=book.assign(request.get('id'),request.get('split'))
        elif action=='lesson_export':return book.export(request.get('split'))
        else:result=None
        if action=='lesson_add' and request.get('auto_assign') is True and result['status']=='confirmed' and not result.get('split'):
            from continuous_learning import automatic_split
            try:result=book.assign(result['id'],automatic_split(result['text']))
            except ValueError as error:note=str(error)
        return {'case':result,'cases':book.list(),'weights_changed':False,'assignment_note':note}
    finally:book.close()
