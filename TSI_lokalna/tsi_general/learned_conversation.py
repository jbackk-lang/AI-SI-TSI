"""Execute read-only tools selected by the trained dialogue policy.

Knowledge and writing guidance come from declared local sources. These tool
outputs are not represented as free generation by the neural model.
"""
import json,re,unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo
def fold(text):return ''.join(c for c in unicodedata.normalize('NFKD',text.lower().replace('ł','l')) if not unicodedata.combining(c))
def ngrams(word):
    value='^'+fold(word)+'$';return {value[i:i+n] for n in (2,3) for i in range(len(value)-n+1)}
def similarity(a,b):
    x,y=ngrams(a),ngrams(b);return 2*len(x&y)/max(1,len(x)+len(y))
def route(app,text,data,session):
    from request_reader import route as request_route
    interpreted=request_route(app,text,data,session)
    if interpreted is not None:return interpreted
    from case_frame_parser import QUESTION_ROLES
    from dialogue_service import words
    first=words(text)[:1]
    if first and QUESTION_ROLES.get(first[0]) in ('time','location','actor','recipient'):
        return app.dialogue.unhandled(text)
    from dialogue_policy import DialoguePolicy
    if not hasattr(app,'_dialogue_policy'):app._dialogue_policy=DialoguePolicy(app.root)
    previous=app.store.history(session)[-1:];turns=[]
    if previous:
        old=previous[0]
        response=old['response']
        term=response.get('definition_term')
        if term and re.fullmatch(
            r'(?:przeciez )?(?:juz )?poda(?:lem|lam)(?: (?:nazwe|slowo|je|ja))?[.!?]*',fold(text.strip())
        ):
            from offline_dictionary import answer
            found=answer(app,term,data.get('response_language','pl'),session)
            if found is not None:return found
            en=data.get('response_language')=='en'
            return dict(status='definition_unavailable',answer_language='en' if en else 'pl',
                        answer=(f'You gave the term "{term}". I could not find it in the local dictionary.' if en
                                else f'Chodzi o "{term}". Nie mam definicji tego hasła w lokalnym słowniku.'))
        if len(old['request'].get('text','').split())<30 and len(old['response'].get('answer','').split())<30:
            turns=[{'role':'user','text':old['request']['text']},{'role':'assistant','text':old['response'].get('answer','')}]
    turns.append({'role':'user','text':text});decision=app._dialogue_policy.predict(turns)
    # A new independent request can be recognised even when previous content is
    # outside this model's bounded dialogue scope. Repair-only requests cannot.
    if decision is None and len(turns)>1:decision=app._dialogue_policy.predict(turns[-1:])
    if decision is None and hasattr(app,'_quantized_dialogue'):
        recalled=app._quantized_dialogue.retrieve(app,session,text)
        if recalled:
            decision=app._dialogue_policy.predict(recalled+[{'role':'user','text':text}])
            if decision:decision['context_retrieval']='quantized_khipu_65'
    if decision is None:return None
    intent=decision['intent'];en=data.get('response_language')=='en';language='en' if en else 'pl'
    decision['interpretation_confirmed']=decision['confidence']>=.95
    if decision['confidence']<.95 and intent not in ('knowledge','internet','clock','definition'):return None
    result={'status':'conversation_result','answer_language':language,'learned_dialogue':decision}
    if intent=='knowledge':
        result['answer']=('I can use mathematical tools, work with supplied text, retrieve notes and read public pages from selected websites. I also have a small reviewed glossary and writing guidance. Give me a task or a source text.' if en else 'Mogę korzystać z narzędzi matematycznych, opracowywać podany tekst, odnajdywać notatki i czytać publiczne strony z wybranych serwisów. Mam też niewielki sprawdzony słownik pojęć i wskazówki pisarskie. Podaj zadanie albo tekst źródłowy.')
        result['capability_source']='installed_tools_and_local_sources'
    elif intent=='internet':
        from si_internet import ALLOWED
        result['answer']=('I can read public HTTPS pages from selected sites, including Wikipedia, NASA, Python documentation and GitHub. Send a link. A connection is checked when the page is fetched.' if en else 'Mogę odczytać publiczne strony HTTPS z wybranych serwisów, m.in. Wikipedii, NASA, dokumentacji Pythona i GitHuba. Podaj link. Połączenie sprawdzę podczas pobierania strony.')
        result['capability']={'configured':True,'connection_tested':False,'allowed_hosts':sorted(ALLOWED)}
    elif intent=='clock':
        from time_matrix import field_constraint
        if field_constraint(text) is None:return None
        now=datetime.now(ZoneInfo('Europe/Warsaw'));result['answer']=('It is ' if en else 'Jest godzina ')+now.strftime('%H:%M:%S')+' (Europe/Warsaw).';result['clock']={'source':'system_clock','timestamp':now.isoformat(),'timezone':'Europe/Warsaw'}
    elif intent=='definition':
        glossary=json.loads((app.root/'data/conversation_glossary.json').read_text(encoding='utf-8'));query=re.findall(r'[^\W\d_]+',text,re.UNICODE);ranked=[]
        for row in glossary:
            score=max((similarity(word,term) for word in query for term in row['terms']),default=0);ranked.append((score,row))
        ranked.sort(key=lambda v:-v[0]);best=ranked[0]
        if best[0]<.65 or best[0]-ranked[1][0]<.10:
            if re.fullmatch(r'[^\W\d_]{1,80}[.?!]?',text.strip()):
                from offline_dictionary import answer
                term=query[0]
                found=answer(app,term,language,session)
                if found is not None:return dict(found,definition_term=term)
                return dict(result,status='needs_clarification',definition_term=term,
                            answer=(f'What would you like to know about "{term}"?' if en
                                    else f'Co chcesz wiedzieć o haśle "{term}"?'))
            result.update(status='needs_clarification',answer='Which term would you like explained?' if en else 'Które pojęcie mam wyjaśnić? Podaj jego nazwę.');return result
        result['answer']=best[1][language];result['evidence']=[best[1][language]];result['source']={'id':best[1]['id'],'kind':'local_reviewed_glossary','retrieval_score':best[0]}
    elif intent=='writing_advice':
        guide=json.loads((app.root/'data/writing_guidance.json').read_text(encoding='utf-8'));result['answer']='\n'.join(row[language] for row in guide);result['source']={'kind':'local_reviewed_guidance','id':'story_planning'}
    elif intent=='arithmetic':
        calculated=app.skills.plan(text);calculated['learned_dialogue']=decision;return calculated
    elif intent=='symbolic':
        from symbolic_functions import route as function_route
        source=re.search(r'(?i)(?:funkcj\w*|function)\s*:?\s*(.+)',text)
        normalized='oblicz funkcję '+source[1] if source else text
        calculated=function_route(app,normalized,session,language)
        if calculated is None:return None
        calculated['learned_dialogue']=decision;return calculated
    else:return None
    return result
