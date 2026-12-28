"""Read-only local dictionary; lookup never trains or modifies neural weights."""
from pathlib import Path
from contextlib import closing
import sqlite3,json,re,hashlib

class OfflineDictionary:
    def __init__(self,root):self.folder=Path(root)/'data/offline_dictionary'
    def lookup(self,word):
        db=self.folder/'dictionary.sqlite'
        if not db.exists():return []
        query=word.strip(' ?!.,:').casefold()
        with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as c:
            rows=c.execute('SELECT word,pos,senses,synonyms,source FROM entries WHERE normal=? LIMIT 12',(query,)).fetchall()
            inflected=c.execute('SELECT DISTINCT e.word,e.pos,e.senses,e.synonyms,e.source FROM forms f JOIN entries e ON e.id=f.entry WHERE f.form=? LIMIT 12',(query,)).fetchall()
            modern_exact=any(any('obsolete' not in s.get('tags',[]) for s in json.loads(r[2])) for r in rows)
            rows=list(dict.fromkeys(rows if modern_exact else rows+inflected))
        entries=[{'word':w,'pos':p,'senses':json.loads(s),'synonyms':json.loads(y),'source':u} for w,p,s,y,u in rows]
        entries.sort(key=lambda e:all('obsolete' in s.get('tags',[]) for s in e['senses']))
        return entries

def answer(app,query,language='pl',session=None):
    if not hasattr(app,'_offline_dictionary'):app._offline_dictionary=OfflineDictionary(app.root)
    entries=app._offline_dictionary.lookup(query)
    if not entries:return None
    en=language=='en';lines=[('Local Polish dictionary: ' if en else 'Lokalny słownik polski: ')+entries[0]['word']];sources=[];number=0;size=0
    for row in entries:
        if row['source'] not in sources:sources.append(row['source'])
        if row['word']!=entries[0]['word']:lines.append(row['word']+' ('+row['pos']+')')
        for sense in row['senses']:
            gloss='; '.join(sense['glosses']);number+=1
            if number>10 or size+len(gloss)>3400:break
            size+=len(gloss);tags=', '.join(sense.get('tags',[]))
            lines.append(f"{number}. "+('['+tags+'] ' if tags else '')+gloss)
            if sense.get('examples') and number<=2:
                example=sense['examples'][0].get('text','')
                if example and len(example)<400:lines.append(('Example: ' if en else 'Przykład: ')+example)
        if number>10:break
    if en:lines.append('Definitions and examples are in Polish, as in the source dictionary.')
    lines.append(('Source: ' if en else 'Źródło: ')+' · '.join(sources))
    if session is not None:
        from context_memory import memory
        body='\n\n'.join(lines)
        memory(app,session).add_source({'name':entries[0]['word'],'reader':'offline_dictionary','origin':sources[0],'authority':'lexical_reference','sha256':hashlib.sha256(body.encode()).hexdigest(),'paragraphs':[[entries[0]['word'],body]]},'dictionary_source')
        app.dialogue.state(session,{'intent':'context','text':body,'source_text':body,'output':body,'missing':[],'language':language,'dictionary_query':query})
        app.store.state(session,'knowledge_source_v1',{})
    return {'status':'local_dictionary_answer','answer':'\n\n'.join(lines),'answer_language':language,'dictionary':{'offline':True,'query':query,'entries':entries,'definition_language':'pl','source':'Polski Wikisłownik / Kaikki','weights_updated':False},'sources':[{'title':e['word'],'url':e['source'],'offline':True} for e in entries]}

def route(app,mode,text,data,session='local'):
    if mode not in ('auto','language'):return None
    match=re.match(r'(?i)^\s*(?:słownik|slownik|dictionary)\s*:\s*(.+)$',text)
    if not match:return None
    language=data.get('response_language','pl');result=answer(app,match[1],language,session)
    if result is not None:return result
    return {'status':'needs_clarification','answer':'No entry found in the local dictionary. Try the base form.' if language=='en' else 'Nie znalazłem hasła w lokalnym słowniku. Spróbuj formy podstawowej.','answer_language':language,'dictionary':{'offline':True,'query':match[1],'found':False}}
