"""Learned public-knowledge routing with bounded source retrieval and explicit evidence."""
from pathlib import Path
import hashlib,json,re,urllib.parse,torch
from torch import nn
from html.parser import HTMLParser

class SourceTables(HTMLParser):
    def __init__(self):super().__init__();self.depth=0;self.row=None;self.cell=None;self.rows=[]
    def handle_starttag(self,tag,attrs):
        if tag=='table':
            if self.depth:self.depth+=1
            elif 'wikitable' in dict(attrs).get('class',''):self.depth=1
        if self.depth==1 and tag=='tr':self.row=[]
        if self.depth==1 and tag in ('th','td'):self.cell=[]
    def handle_data(self,data):
        if self.cell is not None:self.cell.append(data)
    def handle_endtag(self,tag):
        if self.depth==1 and tag in ('td','th') and self.cell is not None:
            if self.row is not None:self.row.append(' '.join(' '.join(self.cell).split()))
            self.cell=None
        if self.depth==1 and tag=='tr' and self.row:
            self.rows.append(self.row);self.row=None
        if tag=='table' and self.depth:self.depth-=1

class KnowledgeReader:
    def __init__(self,root):self.root=Path(root);self.model=None
    @torch.inference_mode()
    def predict(self,text):
        from conversation_encoder import IntentModel,features,words
        if not text.strip() or len(words(text))>48:return None
        if self.model is None:
            folder=self.root/'artifacts/knowledge_routing';self.meta=json.loads((folder/'active.json').read_text())
            path=folder/'model.pt'
            if hashlib.sha256(path.read_bytes()).hexdigest()!=self.meta['sha256']:raise ValueError('Knowledge routing checksum mismatch')
            cp=torch.load(path,map_location='cpu',weights_only=True);self.model=IntentModel();self.model.head[-1]=nn.Linear(64,len(cp['labels']));self.model.load_state_dict(cp['weights']);self.model.eval()
        inputs=[text.strip().strip('?! .')]
        clauses=re.split(r'(?<=[.!?])\s+',text.strip())
        if len(clauses)>1 and '?' not in ' '.join(clauses[:-1]) and not re.search(r'(?i)\b(nie|jeśli|jezeli|jeżeli|unless|if|not)\b',' '.join(clauses[:-1])):
            inputs.append(clauses[-1].strip('?! .'))
        probabilities=self.model(torch.stack([features(t) for t in inputs])).softmax(-1)
        p=probabilities[0]
        if len(inputs)>1 and float(probabilities[-1].max())>=.90:p=probabilities[-1]
        i=int(p.argmax())
        intent=self.meta['labels'][i];threshold={'knowledge':.78,'web_lookup':.85}.get(intent,.90)
        accepted=float(p[i])>=threshold
        # A literal content slot is not an instruction to search that content online.
        if re.match(r'(?i)^\s*(?:przeczytaj|read|stres[cć]|summari[sz]e)\s*:',text):accepted=False
        if intent=='web_lookup' and not re.search(r'(?i)wiki|internet|sieci|źród|zrod|\bweb\b|\bsearch\b|\blookup\b',text):accepted=False
        return {'intent':intent,'confidence':float(p[i]),'accepted':accepted,'threshold':threshold,'model_id':self.meta['model_id']}

def topic(text):
    text=text.strip().strip('?! .')
    clauses=re.split(r'(?<=[.!?])\s+',text)
    if len(clauses)>1 and not re.search(r'(?i)\b(nie|jeśli|jezeli|jeżeli|unless|if|not)\b',' '.join(clauses[:-1])):
        if re.match(r'(?i)^(?:co|czym|jakie|what|tell|explain)\b',clauses[-1]):text=clauses[-1]
    # Extract query slots, never substitute a topic or a factual answer.
    text=re.sub(r'(?i)[,;]?\s*(?:sprawd[zź]|poszukaj|wyszukaj)\s+(?:w|na)\s+(?:wikipedii|wikipedię|wiki|internecie|sieci|źródłach)\s*$','',text)
    text=re.sub(r'(?i)^(?:(?:proszę|prosze|czy możesz|czy mozesz)\s+)?(?:co to jest|czym jest|co wiesz o|wyjaśnij pojęcie|wyjasnij pojecie|opowiedz o|podaj definicję|podaj definicje|co oznacza|jak rozumiesz|czego dotyczy|jakie znasz|jakie istnieją|wymień przykłady|what is|tell me about|explain)\s+','',text)
    text=re.sub(r'(?i)^(?:przeczytaj|wyszukaj|sprawd[zź]|znajdź|znajdz|poszukaj|lookup|read|search)\s+(?:(?:hasło|haslo|informacje|informacji|the web)\s+)?(?:(?:w|na)\s+(?:wikipedii|wikipedię|wiki|internecie|sieci|źródłach)\s*)?(?:(?:o|about|for)\s+)?[-:—]?\s*','',text)
    text=re.sub(r'(?i)\s+(?:on|in)\s+wikipedia$','',text)
    text=re.sub(r'(?i)^wikipedia\s+(?:about\s+)?','',text)
    text=text.lstrip(' ,:—-')
    text=re.sub(r'(?i)^(?:informacj[ęei]|hasło|haslo|hasła)\s+(?:o\s+)?','',text)
    text=re.sub(r'(?i)^(?:co to jest|czym jest|co oznacza|what is)\s+','',text)
    return text.strip(' ?!.,:—-')[:300]

def fetch(query,language):
    from si_internet import get,read_page,Text
    host='en.wikipedia.org' if language=='en' else 'pl.wikipedia.org'
    def search(q):
        params={'action':'query','list':'search','srsearch':q,'srlimit':5,'srinfo':'suggestion','format':'json','utf8':1}
        body,encoding,_,_=get('https://'+host+'/w/api.php?'+urllib.parse.urlencode(params));return json.loads(body.decode(encoding)).get('query',{})
    result=search(query);suggestion=result.get('searchinfo',{}).get('suggestion')
    exact=any(r['title'].casefold()==query.casefold() for r in result.get('search',[]))
    if suggestion and not exact and suggestion.casefold()!=query.casefold():
        corrected=search(suggestion)
        if corrected.get('search'):result=corrected
    hits=result.get('search',[])
    if not hits:return None,[],suggestion
    selected=next((r for r in hits if r['title'].casefold()==query.casefold()),hits[0])
    title=selected['title'];url='https://'+host+'/wiki/'+urllib.parse.quote(title.replace(' ','_'),safe='')
    page=read_page(url);page['title']=title;page['search_query']=suggestion or query
    if title.casefold().startswith(('lista ','list of ')):
        params={'action':'parse','page':title,'prop':'text','format':'json'}
        try:
            body,encoding,_,_=get('https://'+host+'/w/api.php?'+urllib.parse.urlencode(params))
            parser=SourceTables();parser.feed(json.loads(body.decode(encoding)).get('parse',{}).get('text',{}).get('*',''))
            page['table_rows']=parser.rows[:20]
            if page['table_rows']:
                page['excerpt']+='\n\n'+'\n'.join(' · '.join(row[:3]) for row in page['table_rows'])
                page['sha256']=hashlib.sha256(page['sha256'].encode()+body).hexdigest()
        except (OSError,ValueError):page['table_rows']=[]
    return page,[{'title':r['title'],'url':'https://'+host+'/wiki/'+urllib.parse.quote(r['title'].replace(' ','_'),safe='')} for r in hits],suggestion

def route(app,text,data,session):
    decision=data.get('_understanding',{}).get('knowledge_decision')
    if data.get('mode','auto')!='auto':return None
    from dialogue_service import is_reset
    if is_reset(text):
        app.store.state(session,'knowledge_source_v1',{});app.store.state(session,'pending_web_lookup_v1',{});return None
    pending=app.store.state(session,'pending_web_lookup_v1') or {}
    if pending:
        consent=text.strip(' ?!.').casefold()
        if consent in ('tak','yes','wyszukaj','szukaj','search'):
            text='sprawdź w Wiki '+pending['query']
            decision={'intent':'web_lookup','accepted':True,'confidence':1.0,'method':'confirmed_pending_source_choice'}
        elif consent in ('nie','no'):
            app.store.state(session,'pending_web_lookup_v1',{})
            en=data.get('response_language')=='en'
            return {'status':'cancelled','answer':'I will keep working with the active material.' if en else 'Pozostaję przy bieżącym materiale.','answer_language':'en' if en else 'pl'}
        app.store.state(session,'pending_web_lookup_v1',{})
    previous=app.store.state(session,'knowledge_source_v1') or {}
    if previous.get('query') and text.strip(' ?!.').casefold()==previous['query'].casefold():
        decision={'intent':'knowledge','accepted':True,'confidence':1.0,'method':'exact_active_topic_reference'}
    if decision and decision['accepted'] and decision['intent']=='audit':
        from self_validation import check_last
        result=check_last(app,session,data.get('response_language','pl'));result['learned_audit']=decision;return result
    if decision and decision['accepted'] and decision['intent'] in ('source_reference','context_summary'):
        from context_memory import memory
        en=data.get('response_language')=='en';language='en' if en else 'pl'
        page=previous.get('page');sources=memory(app,session).sources(allow_documents=data.get('use_material') is not False)
        if decision['intent']=='source_reference':
            refs=[{'title':page['title'],'url':page['url']}] if page else [{'title':s['name'],'url':s.get('origin')} for s in sources]
            if not refs:return {'status':'needs_clarification','answer':'There is no source in this conversation yet.' if en else 'W tej rozmowie nie mam jeszcze źródła.','answer_language':language,'knowledge_request':decision}
            return {'status':'source_reference','answer':('Sources:\n' if en else 'Źródła:\n')+'\n'.join(r['title']+(' — '+r['url'] if r.get('url') else '') for r in refs),'answer_language':language,'sources':refs,'knowledge_request':decision}
        active=app.dialogue.state(session) or {}
        body=active.get('source_text') or active.get('text') or (page or {}).get('excerpt','')
        if not body:return {'status':'needs_clarification','answer':'Provide the text to summarise.' if en else 'Podaj tekst do skrócenia.','answer_language':language,'knowledge_request':decision}
        from dialogue_service import summarize
        return {'status':'context_summary','answer':('Briefly:\n' if en else 'Krócej:\n')+summarize(body,2),'answer_language':language,'summary_method':'extractive_two_sentences','knowledge_request':decision}
    if not decision or not decision['accepted'] or decision['intent'] not in ('knowledge','web_lookup'):return None
    en=data.get('response_language')=='en';language='en' if en else 'pl';explicit=decision['intent']=='web_lookup'
    # Personal/document questions stay local unless the user explicitly asks for web lookup.
    if not explicit and re.search(r'(?i)\b(mój|moja|moje|moim|nasz|nasza|nasze|my|our|dokumen\w*|tekście|notat\w*)\b',text):return None
    query=topic(text)
    if not query:return {'status':'needs_clarification','answer':'Which topic should I look up?' if en else 'Jakie hasło mam wyszukać?','answer_language':language}
    if not explicit and data.get('use_material') is True:
        from context_memory import memory
        sources=memory(app,session).sources()
        terms=set(re.findall(r'\w+',query.casefold()))
        content=' '.join(p for s in sources for _,p in s.get('paragraphs',[])).casefold()
        if terms and any(t in content for t in terms):return None
        app.store.state(session,'pending_web_lookup_v1',{'query':query,'request':text})
        return {'status':'needs_clarification','answer':('The active material does not cover this topic. Search Wikipedia? Reply yes, or write “lookup '+query+' on Wikipedia”.' if en else 'W bieżącym materiale nie znajduję tego tematu. Wyszukać w Wikipedii? Odpowiedz „tak” albo napisz „sprawdź w Wiki '+query+'”.'),'answer_language':language,'knowledge_request':decision,'missing':['source_choice'],'query':query}
    state=app.store.state(session,'knowledge_source_v1') or {}
    page=state.get('page') if state.get('query','').casefold()==query.casefold() and state.get('language')==language else None
    cached=page is not None;hits=state.get('hits',[]) if cached else []
    if not cached:
        for attempt in range(2):
            try:
                page,hits,suggestion=fetch(query,language);break
            except (OSError,ValueError) as error:
                if attempt==0:continue
                app.store.state(session,'pending_web_lookup_v1',{'query':query,'request':text})
                return {'status':'source_unavailable','answer':('I could not retrieve the source. Reply yes to retry, or paste its text.' if en else 'Nie udało się pobrać źródła. Odpowiedz „tak”, aby ponowić wyszukiwanie, albo wklej jego treść.'),'answer_language':language,'knowledge_request':decision,'source_error':type(error).__name__}
    if not page:return {'status':'needs_clarification','answer':('No matching article was found. Refine the topic.' if en else 'Nie znalazłem pasującego hasła. Doprecyzuj nazwę tematu.'),'answer_language':language,'knowledge_request':decision,'query':query}
    body=page['excerpt'];paragraphs=[p.strip() for p in body.split('\n\n') if p.strip() and not p.lstrip().startswith('==')]
    excerpt='\n\n'.join(paragraphs[:3])[:2200]
    if page.get('table_rows'):
        excerpt=paragraphs[0]+'\n\n'+'\n'.join(' · '.join(row[:3]) for row in page['table_rows'][:14])
    if not cached:
        from context_memory import memory
        memory(app,session).add_source({'name':page['title'],'reader':'web_source','origin':page['url'],'authority':'unverified_web_material','sha256':page['sha256'],'checked_at':page['checked_at'],'paragraphs':[[page['title']+f', {i}',p] for i,p in enumerate(paragraphs,1)]},'web_source')
        app.store.state(session,'knowledge_source_v1',{'query':query,'page':page,'hits':hits,'language':language})
        # Replace a stale request for pasted text with the fetched article, keeping revision history.
        app.dialogue.state(session,{'intent':'context','text':body,'source_text':body,'output':body,'missing':[],'language':language})
    answer=('From Wikipedia — ' if en else 'Z Wikipedii — ')+page['title']+':\n\n'+excerpt+'\n\n'+('Source: ' if en else 'Źródło: ')+page['url']
    return {'status':'knowledge_source_answer','answer':answer,'answer_language':language,'knowledge_request':decision,'query':query,'sources':[{'title':page['title'],'url':page['url'],'sha256':page['sha256'],'checked_at':page['checked_at']}],'evidence':excerpt,'source_cached':cached,'search_candidates':hits,'evidence_scope':'quoted_web_excerpt'}
