"""Experimental training-time feedback, separate from token chronology."""
import hashlib,json,math,sqlite3
from pathlib import Path

class LearningClock:
    def __init__(self,base_lr,baseline):
        if not math.isfinite(base_lr) or base_lr<=0:raise ValueError('Positive finite learning rate required')
        self.base_lr=base_lr;self.reference={}
        for topic,r in baseline.items():
            if r['total']<=0:raise ValueError('A measured baseline is required')
            self.reference[topic]=r['correct']/r['total']
        self.smoothed_drop=0.;self.review_credit=0.;self.observations=[]
        self.learning_rate=base_lr;self.review_fraction=.2

    def observe(self,step,elapsed_seconds,topics):
        if self.observations and (step<=self.observations[-1]['step'] or elapsed_seconds<self.observations[-1]['elapsed_seconds']):
            raise ValueError('Observations must advance in training time')
        drops={}
        for topic,reference in self.reference.items():
            r=topics.get(topic)
            if r is None or r['total']<=0:raise ValueError('Missing retention measurement: '+topic)
            drops[topic]=max(0.,reference-r['correct']/r['total'])
        current=max(drops.values(),default=0.)
        self.smoothed_drop=.5*self.smoothed_drop+.5*current
        self.learning_rate=self.base_lr/(1.+4.*self.smoothed_drop)
        self.review_fraction=min(.8,.2+self.smoothed_drop)
        report=dict(step=step,elapsed_seconds=elapsed_seconds,decline_by_topic=drops,
            smoothed_drop=self.smoothed_drop,learning_rate=self.learning_rate,
            review_fraction=self.review_fraction,stop=False,
            policy='experimental continuous feedback; coefficients not calibrated for TSI')
        self.observations.append(report)
        return report

    def review_next(self):
        self.review_credit+=self.review_fraction
        if self.review_credit>=1.:
            self.review_credit-=1.;return True
        return False

def checkpoint_memory_pair(checkpoint,memory,rule_hashes,manifest):
    """Publish a verifiable pair after an update boundary; no hidden state cache."""
    checkpoint=Path(checkpoint);manifest=Path(manifest)
    snapshot=manifest.with_suffix('.memory.sqlite')
    temporary=snapshot.with_suffix('.tmp.sqlite')
    memory.db.commit()
    target=sqlite3.connect(temporary)
    try:
        memory.db.backup(target)
        assert target.execute('PRAGMA quick_check').fetchone()[0]=='ok'
    finally:target.close()
    temporary.replace(snapshot)
    digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    value=dict(checkpoint=checkpoint.name,checkpoint_sha256=digest(checkpoint),
        memory_snapshot=snapshot.name,memory_sha256=digest(snapshot),
        rule_hashes=list(rule_hashes),memory_summary=memory.summary(),
        interpretation='matching saved artifacts; semantic retention is measured separately')
    temporary_manifest=manifest.with_suffix('.tmp.json')
    temporary_manifest.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    temporary_manifest.replace(manifest)
    return value

def verify_memory_pair(manifest,rule_hashes):
    manifest=Path(manifest);value=json.loads(manifest.read_text(encoding='utf-8'))
    if value['rule_hashes']!=list(rule_hashes):raise ValueError('Rule versions differ')
    for name,hash_name in (('checkpoint','checkpoint_sha256'),('memory_snapshot','memory_sha256')):
        name_path=Path(value[name])
        if name_path.name!=value[name]:raise ValueError('Snapshot must be beside its manifest')
        path=manifest.parent/name_path
        if hashlib.sha256(path.read_bytes()).hexdigest()!=value[hash_name]:raise ValueError('Snapshot versions differ: '+name)
    return True
