"""One sense-record interface for the existing learned-word shelf and dictionary.

Reuses NewWordBuffer's add/choose/define/undo storage; never supplies a response
in place of the neural decoder. Group selection is an explicit retrieval call.
"""
import json,sqlite3
from contextlib import closing
from pathlib import Path
from meaning_network import MeaningNetwork
from new_word_buffer import NewWordBuffer


class WordMemory:
    def __init__(self,dictionary,network,shelf_path):
        self.graph=MeaningNetwork(Path(shelf_path).parent,network_path=network,forms_path=dictionary)
        self.shelf=NewWordBuffer(Path(shelf_path).parent,path=shelf_path,network=self.graph)
        self.anchor_path=Path(shelf_path).parent.parent/'data/math_word_concepts_0_10_20261027.json'

    def anchors(self):
        from tsi_semantic_anchors import SemanticAnchors
        if not self.anchor_path.is_file():
            raise ValueError('Semantic reference bank is not available')
        manifest=self.anchor_path.parent/'semantic_anchor_banks.json'
        extra=[]
        if manifest.is_file():
            for relative in json.loads(manifest.read_text(encoding='utf-8'))['supplements']:
                path=(self.anchor_path.parent/relative).resolve()
                if not path.is_relative_to(self.anchor_path.parent.resolve()):
                    raise ValueError('Anchor bank must stay inside the dictionary data directory')
                extra.append(path)
        return SemanticAnchors(self.anchor_path,word_memory=self,supplements=extra)

    def anchor(self,word,topic=None):
        return self.anchors().lookup(word,topic)

    @staticmethod
    def record(branch,kind,form=None):
        return dict(id=str(branch['id']),word=branch.get('word',form),
            form=form or branch.get('word'),pos=branch.get('pos'),
            glosses=branch.get('glosses',[]),examples=branch.get('examples',[]),
            topics=branch.get('topics',[]),edges=branch.get('edges',[]),
            source=branch['source'],kind=kind,path=branch.get('path',[]),
            meaning_not_world_fact=True)

    def lookup(self,word,profile='default',topic='general'):
        selected=self.shelf.selected_for(profile,word,topic)
        records=([self.record(selected['meaning'],'learned_word',word)] if selected else [])
        records += [self.record(b,'dictionary',word) for b in self.graph.lookup(word)]
        return self.result(records,dict(kind='lookup',word=word),profile,topic)

    def group(self,field,value,limit=8,offset=0,profile='default',topic='general'):
        self.shelf.profile(profile)
        if not isinstance(value,str) or not value or len(value)>120:
            raise ValueError('Expected bounded group value')
        if type(limit) is not int or not 1<=limit<=50 or type(offset) is not int or offset<0:
            raise ValueError('Invalid lexical page')
        # Parameterized queries and sense-specific IDs retain provenance.
        queries={
            'pos':('JOIN senses s ON s.lexeme=l.id','l.pos=?'),
            'topic':('JOIN senses s ON s.lexeme=l.id JOIN topics t ON t.sense=s.id','t.topic=?'),
            'name':('JOIN senses s ON s.lexeme=l.id JOIN names n ON n.lexeme=l.id','n.category=?'),
            'hypernym':('JOIN senses s ON s.lexeme=l.id JOIN edges e ON e.lexeme=l.id AND e.sense_key=s.sense_key',"e.kind='hypernyms' AND e.target=?"),
        }
        if field not in queries:raise ValueError('Unsupported lexical group field')
        local=[]
        with closing(self.shelf.connect()) as db:
            for row in db.execute("SELECT selected FROM words WHERE profile=? AND topic=? AND selected!='' ORDER BY normal",(profile,topic)):
                meaning=json.loads(row['selected'])
                matches=(field=='pos' and meaning.get('pos')==value) or (field=='topic' and value in meaning.get('topics',[]))
                if matches:local.append(self.record(meaning,'learned_word'))
        local_page=local[offset:offset+limit]
        remaining=limit-len(local_page)
        join,where=queries[field]
        with closing(sqlite3.connect(self.graph.path.as_uri()+'?mode=ro',uri=True)) as db:
            # Page words first so a polysemous word cannot consume the whole page.
            selected=db.execute('SELECT DISTINCT l.id,l.word,l.normal FROM lexemes l '+join+
                ' WHERE '+where+' ORDER BY l.normal,l.id LIMIT ? OFFSET ?',(value,remaining,max(0,offset-len(local)))).fetchall()
            rows=local_page[:]
            for lexeme,word,normal in selected:
                ids={str(r[0]) for r in db.execute('SELECT DISTINCT s.id FROM lexemes l '+join+
                    ' WHERE '+where+' AND l.id=?',(value,lexeme))}
                rows += [self.record(b,'dictionary_group',word) for b in self.graph.lookup(word)
                    if b['lexeme_id']==lexeme and b['id'] in ids]
        return self.result(rows,dict(kind='group',field=field,value=value,limit=limit,offset=offset),profile,topic)

    @staticmethod
    def result(records,request,profile,topic):
        return dict(schema='tsi.word-memory/1',request=request,profile=profile,topic=topic,
            records=records,task_answer_generated=False,automatic_sense_selection=False)

    def retrieve(self,request,profile='default',topic='general'):
        if not isinstance(request,dict):raise ValueError('Expected lexical request')
        if request.get('kind')=='lookup' and 'word' in request and set(request)<= {'kind','word','view','limit'}:
            if request.get('view','meaning') not in ('meaning','word','form'):raise ValueError('Unsupported lexical view')
            limit=request.get('limit',50)
            if type(limit) is not int or not 1<=limit<=50:raise ValueError('Invalid lexical record limit')
            result=self.lookup(request['word'],profile,topic)
            result['candidate_total']=len(result['records'])
            result['records']=result['records'][:limit]
            result['request']=dict(request)
            return result
        if request.get('kind')=='group' and {'field','value'}<=set(request) and set(request)<= {'kind','field','value','limit','offset'}:
            return self.group(request['field'],request['value'],request.get('limit',8),request.get('offset',0),profile,topic)
        raise ValueError('Unsupported lexical request')

    def prepare(self,text,request,max_bytes,profile='default',topic='general'):
        if isinstance(request,dict) and request.get('kind')=='anchor':
            if set(request)!={'kind','concept_id','field'}:
                raise ValueError('Specify a concept ID and requested field')
            reference=self.anchors().prepare(request['concept_id'],request['field'])
            if reference['status']!='ready':
                raise ValueError('Missing semantic anchor; clarification is required')
            prepared='PYTANIE\n'+text+'\n'+reference['text']
            if len(prepared.encode('utf-8'))>max_bytes:
                raise ValueError('Concept reference exceeds the input budget')
            return dict(text=prepared,evidence=[reference],records=[],omitted_records=[],
                        task_answer_generated=False,requested_field=request['field'])
        result=self.retrieve(request,profile,topic)
        from tsi_lexical_wire import prepare_lexical_input
        prepared=prepare_lexical_input(text,result['records'],max_bytes,
            include_meaning=request['kind']=='lookup' and request.get('view','meaning')=='meaning')
        if request.get('view')=='form':
            for span in prepared['record_spans']:
                value=next(f for f in span['fields'] if f['field']=='forma')
                span.update(field='FORMA',text=value['text'],word_byte_start=value['byte_start'],word_byte_end=value['byte_end'])
        return {**result,**prepared,'evidence':[dict(lemma=r['word'],source=r['source'],
            sense_id=r['id'],kind=r['kind']) for r in prepared['included_records']]}
