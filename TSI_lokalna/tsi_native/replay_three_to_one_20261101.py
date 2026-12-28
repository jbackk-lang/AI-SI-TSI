"""Three previously introduced lessons, then one genuinely new lesson pair."""
import hashlib,json

def identity(row):
    payload=json.dumps([row['source'],row['answer']],ensure_ascii=False,separators=(',',':'))
    return hashlib.sha256(payload.encode()).hexdigest()

def unique(rows):
    return list({identity(row):row for row in rows}.values())

def new_lessons():
    names=('Leon','Marta','Igor','Nina','Julia','Filip','Sonia','Helena','Magda','Alicja',
           'Oskar','Krystian','Jakub','Wojtek','Michał','Łukasz','Kamil','Monika','Daria',
           'Anna','Teresa','Barbara','Karol','Marek','Robert')
    actions=('czyta list','niesie plecak','rysuje koło','otwiera okno','pisze list',
             'czyta książkę','pakuje torbę','ogląda obraz')
    rows=[]
    for name in names:
        for action in actions:
            sentence=name+' '+action+'.'
            for question in ('Co robi '+name+'?','Co robi ta osoba?'):
                rows.append(dict(source='U: '+sentence+'\n'+question+'\nA:',answer=sentence,kind='new_source_answer'))
    return rows

class ReplaySchedule:
    def __init__(self,previous,new,rng,state=None,stratified=None,priority_answers=None):
        self.previous=unique(previous);self.new=unique(new);self.rng=rng
        previous_ids={identity(row) for row in self.previous}
        self.new=[row for row in self.new if identity(row) not in previous_ids]
        if len(self.previous)<3 or not self.new:raise ValueError('Three prior lessons and unused new lessons required')
        self.manifest=hashlib.sha256(json.dumps([sorted(previous_ids),[identity(r) for r in self.new]]).encode()).hexdigest()
        self.order=None;self.cursor=0;self.promoted=[];self.pending=None;self.replayed=0;self.introduced=0
        self.stratified=bool((state or {}).get('stratified',False) if stratified is None else stratified)
        self.priority_answers=list((state or {}).get('priority_answers',[]) if priority_answers is None else priority_answers)
        if state is not None:
            if state['manifest']!=self.manifest:raise ValueError('Curriculum changed during resume')
            self.order=list(state['order']) if state['order'] is not None else None
            self.cursor=state['cursor'];self.promoted=list(state['promoted'])
            self.replayed=state['replayed'];self.introduced=state['introduced']

    def next(self):
        if self.pending is not None:raise RuntimeError('Previous lesson batch must be committed first')
        if self.order is None:
            self.order=list(range(len(self.new)));self.rng.shuffle(self.order)
        if self.cursor>=len(self.order):raise StopIteration('No unused lessons remain; do not relabel repeats as new')
        pool=self.previous+[self.new[i] for i in self.promoted]
        sources=[r for r in pool if r.get('kind') in ('source_answer','new_source_answer')]
        copies=[r for r in pool if r.get('kind') in ('repetition','diverse_repetition')]
        dialogues=[r for r in pool if r.get('kind')=='dialogue_training']
        if self.stratified and sources and copies and dialogues:
            def choose(group):
                priority=[r for r in group if r['answer'] in self.priority_answers]
                return self.rng.choice(priority if priority and self.rng.random()<.5 else group)
            replay=[choose(sources),choose(copies),choose(dialogues)]
        else:replay=self.rng.sample(pool,3)
        index=self.order[self.cursor];self.pending=index;self.cursor+=1
        return [dict(r,lesson_role='replay') for r in replay]+[dict(self.new[index],lesson_role='new')]

    def commit(self):
        if self.pending is not None:
            self.promoted.append(self.pending);self.pending=None
            self.replayed+=3;self.introduced+=1

    def state(self):
        if self.pending is not None:raise RuntimeError('Cannot save an uncommitted lesson batch')
        return dict(manifest=self.manifest,order=list(self.order) if self.order is not None else None,cursor=self.cursor,promoted=list(self.promoted),
                    replayed=self.replayed,introduced=self.introduced,ratio=[3,1],
                    stratified=self.stratified,priority_answers=list(self.priority_answers))
