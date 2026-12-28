import sys,json,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent/'modules'))
try:
 from si_docs import load,sentences,prepare,answer_core
 request=json.load(sys.stdin);sents=[]
 for filename in request.get('paths',[]):
  p=Path(filename)
  if p.suffix.lower()=='.docx':
   with zipfile.ZipFile(p) as z:
    if sum(v.file_size for v in z.infolist())>32*1024*1024:raise ValueError('Rozpakowany dokument przekracza 32 MB.')
  sents.extend(sentences(load(p)))
  if sum(len(t) for _,t in sents)>2000000:raise ValueError('Dokumenty przekraczają limit 2 milionów znaków.')
 if request.get('paragraphs'):sents.extend(sentences(request['paragraphs']))
 if sum(len(t) for _,t in sents)>2000000:raise ValueError('Materiał przekracza 2 miliony znaków.')
 if not sents:raise ValueError('Dokumenty nie zawierają odczytywalnego tekstu.')
 result=answer_core(sents,prepare(sents),request['text'],request.get('names') or [Path(p).name for p in request.get('paths',[])],language=request.get('response_language'))
 if result.get('state')=='not_found':
  from evidence_search import partial_evidence
  candidates=partial_evidence(sents,request['text'])
  if candidates:
   en=request.get('response_language')=='en'
   result={'state':'unresolved','answer':('I found related passages, but have not confirmed a complete answer:' if en else 'Znalazłem powiązane fragmenty, ale nie potwierdziłem pełnej odpowiedzi:')+'\n'+'\n'.join(row['citation']+': „'+row['sentence']+'”' for row in candidates),'evidence':candidates,'evidence_only':True,'missing':['requested_information'],'files':request.get('names',[])}
 print(json.dumps(result,ensure_ascii=True))
except Exception as e:print(json.dumps({'error':str(e)},ensure_ascii=True));sys.exit(1)
