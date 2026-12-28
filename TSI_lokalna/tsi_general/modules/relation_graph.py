"""Explicit semantic adapter and persistent verified graph, not general NLU."""
import json,re,os,tempfile
from pathlib import Path
ENTITY=r"([A-Z][a-zA-Z]*(?:[-][A-Z][a-zA-Z]*)?)"
FORWARD=[rf"{ENTITY} points to {ENTITY}",rf"{ENTITY} links to {ENTITY}",rf"{ENTITY} leads to {ENTITY}",rf"{ENTITY} is connected to {ENTITY}",rf"The next contact of {ENTITY} is {ENTITY}",rf"The link from {ENTITY} leads to {ENTITY}"]
REVERSE=[rf"{ENTITY} is pointed to by {ENTITY}",rf"{ENTITY} is reached from {ENTITY}",rf"{ENTITY} is the next contact of {ENTITY}"]
def interpret(text):
    text=text.strip().rstrip('.').strip()
    # Optional wrappers never change relation direction.
    for prefix in ('According to the record, ','The record states that ','In this record, '):
        if text.startswith(prefix):text=text[len(prefix):];break
    tentative=False
    for prefix in ('Maybe ','Perhaps ','I think '):
        if text.startswith(prefix):tentative=True;text=text[len(prefix):];break
    negative=False
    for before,after in [(' does not point to ',' points to '),(' does not link to ',' links to '),(' does not lead to ',' leads to '),(' is not connected to ',' is connected to '),(' is not pointed to by ',' is pointed to by '),(' is not reached from ',' is reached from '),(' is not the next contact of ',' is the next contact of ')]:
        if before in text:negative=True;text=text.replace(before,after,1);break
    for reverse,patterns in ((False,FORWARD),(True,REVERSE)):
        for pattern in patterns:
            m=re.fullmatch(pattern,text)
            if m:
                a,b=m.groups();a,b=(b,a) if reverse else (a,b)
                return {'status':'hypothesis' if tentative else 'negative' if negative else 'assertion','source':a,'target':b,'negative':negative}
    return {'status':'clarification','reason':'Meaning outside the explicitly supported relation grammar.'}
class Conversation:
    def __init__(self):self.facts={};self.pending=None;self.journal=[]
    def submit(self,text):
        parsed=interpret(text);self.pending=None if parsed['status']=='clarification' else {**parsed,'text':text}
        return parsed
    def confirm(self,source):
        if not source or not source.strip():raise ValueError('External confirmation source required')
        if self.pending is None:raise ValueError('No interpretable pending statement')
        p=self.pending;sign='negative' if p['negative'] else 'positive'
        bucket=self.facts.setdefault(p['source'],{'positive':[],'negative':[]})
        if p['target'] not in bucket[sign]:bucket[sign].append(p['target'])
        self.journal.append({**p,'confirmation_source':source});self.pending=None
    def resolve(self,name,target,source):
        if not source or not source.strip():raise ValueError('External confirmation source required')
        if name not in self.facts or target not in self.facts[name]['positive']:raise ValueError('Choose an existing conflicting candidate')
        old=self.facts[name]
        self.journal.append({'action':'resolve','source':name,'target':target,'previous':old,'confirmation_source':source})
        self.facts[name]={'positive':[target],'negative':[x for x in old['negative'] if x!=target]}
    def follow(self,name,hops):
        if not isinstance(hops,int) or not 1<=hops<=100:raise ValueError('Use 1 through 100 links')
        path=[name]
        for _ in range(hops):
            f=self.facts.get(name,{'positive':[],'negative':[]});positive=f['positive'];negative=f['negative']
            if len(positive)>1 or any(x in negative for x in positive):return {'status':'conflict','path':path}
            if not positive:return {'status':'missing','path':path}
            name=positive[0];path.append(name)
        return {'status':'supported','answer':name,'path':path}
    def save(self,path):
        path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
        fd,tmp=tempfile.mkstemp(dir=path.parent,prefix=path.name,suffix='.tmp')
        try:
            with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump({'schema':1,'facts':self.facts,'pending':self.pending,'journal':self.journal},f,ensure_ascii=False,indent=2)
            os.replace(tmp,path)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    @classmethod
    def load(cls,path):
        data=json.loads(Path(path).read_text(encoding='utf-8'))
        if data.get('schema')!=1:raise ValueError('Unsupported session version')
        s=cls();s.facts=data['facts'];s.pending=data['pending'];s.journal=data['journal'];return s
