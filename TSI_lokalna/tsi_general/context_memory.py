"""Versioned session evidence. Source material and tool results keep distinct authority."""
from contextlib import closing
import hashlib,json,uuid,datetime
SOURCE_KINDS=('document','pasted_text','conversation_text','web_source','user_note','dictionary_source')
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
class ContextMemory:
    def __init__(self,store,session):
        self.store,self.session=store,session
        with closing(store.connect()) as c,c:
            c.execute('CREATE TABLE IF NOT EXISTS context_evidence(session TEXT,id TEXT,revision INTEGER,kind TEXT,payload TEXT,active INTEGER,created TEXT,PRIMARY KEY(session,id,revision))')
            c.execute('CREATE INDEX IF NOT EXISTS context_evidence_active ON context_evidence(session,active,kind)')
    def put(self,identifier,kind,payload):
        with closing(self.store.connect()) as c,c:
            old=c.execute('SELECT revision,payload,active FROM context_evidence WHERE session=? AND id=? ORDER BY revision DESC LIMIT 1',(self.session,identifier)).fetchone()
            if old and old[2] and json.loads(old[1])==payload:return identifier
            revision=old[0]+1 if old else 1
            c.execute('UPDATE context_evidence SET active=0 WHERE session=? AND id=?',(self.session,identifier))
            c.execute('INSERT INTO context_evidence VALUES(?,?,?,?,?,?,?)',(self.session,identifier,revision,kind,json.dumps(payload,ensure_ascii=False),1,now()))
        return identifier
    def entries(self,kinds=None):
        if kinds is not None:
            kinds=tuple(kinds)
            if not kinds:return []
        sql='SELECT id,revision,kind,payload,created FROM context_evidence WHERE session=? AND active=1'
        params=[self.session]
        if kinds is not None:
            sql+=' AND kind IN ('+','.join('?' for _ in kinds)+')';params.extend(kinds)
        with closing(self.store.connect()) as c:
            rows=c.execute(sql+' ORDER BY rowid',params).fetchall()
        return [dict(json.loads(p),id=i,revision=r,kind=k,recorded_at=t) for i,r,k,p,t in rows]

    def sources(self,allow_documents=True):
        kinds=SOURCE_KINDS if allow_documents else ('conversation_text','web_source','dictionary_source')
        return self.entries(kinds)
    def clear(self,kinds=None):
        with closing(self.store.connect()) as c,c:
            if kinds is None:c.execute('UPDATE context_evidence SET active=0 WHERE session=?',(self.session,))
            else:
                for kind in kinds:c.execute('UPDATE context_evidence SET active=0 WHERE session=? AND kind=?',(self.session,kind))
    def add_source(self,source,kind=None,identifier=None):
        source=dict(source);kind=kind or ('pasted_text' if source.get('reader')=='pasted_text' else 'document')
        source.setdefault('authority','user_provided');source.setdefault('origin',source.get('reader',kind))
        if identifier is not None:
            if kind!='conversation_text' or not (identifier=='conversation-text' or identifier.startswith('conversation-text-')):
                raise ValueError('Explicit identifier is reserved for conversation revisions')
        else:
            previous=next((row for row in self.entries(('conversation_text',)) if row.get('sha256')==source['sha256']),None) if kind=='conversation_text' else None
            identifier=previous['id'] if previous is not None else ('conversation-text-'+source['sha256'] if kind=='conversation_text' else source['sha256'])
        # Registry metadata is reconstructed, never trusted from imported JSON.
        for key in ('id','kind','revision','recorded_at'):source.pop(key,None)
        return self.put(identifier,kind,source)
    def conversation_text(self,text,identifier=None):
        source={'name':'Tekst rozmowy','reader':'conversation_text','sha256':hashlib.sha256(text.encode()).hexdigest(),'paragraphs':[[f'Tekst rozmowy, akapit {i}',p] for i,p in enumerate(text.splitlines(),1) if p.strip()]}
        if identifier is None:
            # Repeated saves of the same source are not additional documents.
            previous=next((row for row in self.entries(('conversation_text',)) if row.get('sha256')==source['sha256']),None)
            if previous is not None:identifier=previous['id']
        return self.add_source(source,'conversation_text',identifier=identifier)
    def response(self,text,result):
        if result.get('self_validation_request'):return None
        selected={k:result[k] for k in ('answer','status','state','validation','language_validation','meaning_validation','sentence','span','citation','material_sources','self_validation','understanding','execution_record','response_original','planning','workflow') if k in result}
        identifier='response-'+uuid.uuid4().hex
        self.put(identifier,'audit_response' if result.get('self_validation_request') else 'tool_result',{'request':text,'response':selected,'authority':'derived_result','origin':'TSI','source_refs':result.get('material_sources') or result.get('understanding',{}).get('source_refs',[])})
        with closing(self.store.connect()) as c:
            row=c.execute('SELECT revision FROM context_evidence WHERE session=? AND id=? AND active=1 ORDER BY revision DESC LIMIT 1',(self.session,identifier)).fetchone()
        return {'id':identifier,'revision':row[0] if row else 1}
    def latest_response(self):
        with closing(self.store.connect()) as c:
            row=c.execute('SELECT id,revision,kind,payload,created FROM context_evidence WHERE session=? AND active=1 AND kind=? ORDER BY rowid DESC LIMIT 1',(self.session,'tool_result')).fetchone()
        if row is None:return None
        i,r,k,p,t=row
        return dict(json.loads(p),id=i,revision=r,kind=k,recorded_at=t)

    def resolve(self,reference):
        with closing(self.store.connect()) as c:
            row=c.execute('SELECT payload FROM context_evidence WHERE session=? AND id=? AND revision=?',(self.session,reference.get('id'),reference.get('revision'))).fetchone()
        return json.loads(row[0]) if row else None
    def migrate(self):
        if self.store.state(self.session,'context_evidence_migrated_v2'):return
        old=self.store.state(self.session,'document_material_v1') or {}
        for source in old.get('sources',[]):self.add_source(source)
        state=self.store.state(self.session,'dialogue_v1') or {};text=state.get('source_text') or state.get('text')
        if text:self.conversation_text(text)
        self.store.state(self.session,'document_material_v1',{})
        self.store.state(self.session,'context_evidence_migrated_v2',{'done':True})
def memory(app,session):
    value=ContextMemory(app.store,session);value.migrate();return value

def register_note(registry,identifier):
    with closing(registry.store.connect()) as c:
        row=c.execute('SELECT title,body FROM records WHERE id=?',(identifier,)).fetchone()
    if row:
        title,body=row
        registry.add_source({'name':title,'reader':'persistent_note','record_id':identifier,'sha256':hashlib.sha256(body.encode()).hexdigest(),'paragraphs':[[title,body]],'authority':'user_provided'},'user_note')
