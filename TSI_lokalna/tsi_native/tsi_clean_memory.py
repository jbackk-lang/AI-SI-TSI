"""Persistent verified training lessons; test observations are never replayed."""
import hashlib,json,sqlite3
from pathlib import Path

class VerifiedMemory:
    def __init__(self,path=None):
        self.path=Path(path) if path else Path(__file__).resolve().parent/'data/tsi_clean_memory.sqlite'
        self.path.parent.mkdir(exist_ok=True)
        self.db=sqlite3.connect(self.path,timeout=10)
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript('''
          CREATE TABLE IF NOT EXISTS lessons (
            key TEXT PRIMARY KEY, input TEXT NOT NULL, answer TEXT NOT NULL,
            topic TEXT NOT NULL, rule_hashes TEXT NOT NULL, rule_id TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS observations (
            run TEXT, step INTEGER, split TEXT, input TEXT, expected TEXT,
            chosen TEXT, correct INTEGER, rule_id TEXT,
            PRIMARY KEY(run,step,split,input));
          CREATE TABLE IF NOT EXISTS passed_stages (
            run TEXT, step INTEGER, topic TEXT, checkpoint_sha256 TEXT,
            rule_hashes TEXT, PRIMARY KEY(run,topic));
        ''')

    def register_train(self,rows,model,topic):
        hashes=json.dumps(model.rules.hashes)
        for row in rows:
            result=model.answer(row['text'])
            if result.get('status')!='answered' or result['text']!=row['answer']:
                raise ValueError('Training memory rejected a label not confirmed by rules')
            key=hashlib.sha256((topic+'\0'+row['text']).encode()).hexdigest()
            self.db.execute('INSERT OR REPLACE INTO lessons VALUES (?,?,?,?,?,?)',
                (key,row['text'],row['answer'],topic,hashes,result['rule_id']))
        self.db.commit()

    def replay(self,model,rng,topic):
        rows=list(self.db.execute('SELECT key,input,answer FROM lessons WHERE topic=? AND rule_hashes=?',
            (topic,json.dumps(model.rules.hashes))))
        selected=[]
        for value in 'TFU':
            group=[r for r in rows if r[2]==value]
            if group:
                key,text,answer=rng.choice(group)
                selected.append(dict(id='memory-'+key,text=text,answer=answer,kind='logic'))
        return selected

    def replay_passed(self,model,rng):
        rows=list(self.db.execute('SELECT key,input,answer FROM lessons WHERE topic IN (SELECT topic FROM passed_stages) AND rule_hashes=?',
            (json.dumps(model.rules.hashes),)))
        selected=[]
        for value in 'TFU':
            group=[r for r in rows if r[2]==value]
            if group:
                key,text,answer=rng.choice(group)
                selected.append(dict(id='passed-memory-'+key,text=text,answer=answer,kind='logic'))
        return selected

    def replay_passed_by_topic(self,model,rng):
        """Retain every qualified topic and value, using training lessons only."""
        rows=list(self.db.execute('SELECT key,input,answer,topic FROM lessons WHERE topic IN (SELECT topic FROM passed_stages WHERE rule_hashes=?) AND rule_hashes=?',
            (json.dumps(model.rules.hashes),json.dumps(model.rules.hashes))))
        selected=[]
        for topic in sorted({r[3] for r in rows}):
            for value in 'TFU':
                group=[r for r in rows if r[3]==topic and r[2]==value]
                if group:
                    key,text,answer,_=rng.choice(group)
                    selected.append(dict(id='topic-memory-'+key,text=text,answer=answer,kind='logic',replay_topic=topic))
        return selected

    def observe(self,rows,model,run,step,split):
        if split not in ('dev','held'):raise ValueError('Declare the observation split')
        for row in rows:
            text=row['input'];result=model.answer(text)
            if result.get('status')!='answered' or result['text']!=row['answer']:
                raise ValueError('Observed test label contradicts mathematical rules')
            self.db.execute('INSERT OR REPLACE INTO observations VALUES (?,?,?,?,?,?,?,?)',
                (run,step,split,text,row['answer'],row['text'],int(row['correct']),result['rule_id']))
        self.db.commit()

    def passed(self,run,step,topic,checkpoint,model):
        checksum=hashlib.sha256(Path(checkpoint).read_bytes()).hexdigest()
        self.db.execute('INSERT OR REPLACE INTO passed_stages VALUES (?,?,?,?,?)',
            (run,step,topic,checksum,json.dumps(model.rules.hashes)))
        self.db.commit()

    def summary(self):
        return dict(verified_training_lessons=self.db.execute('SELECT COUNT(*) FROM lessons').fetchone()[0],
                    test_observations=self.db.execute('SELECT COUNT(*) FROM observations').fetchone()[0],
                    passed_stages=self.db.execute('SELECT COUNT(*) FROM passed_stages').fetchone()[0],
                    observation_rows_trainable=False)
