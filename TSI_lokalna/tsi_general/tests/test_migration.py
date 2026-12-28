import sys,json,shutil,base64,threading,urllib.request,urllib.error
from pathlib import Path
import pytest
DEPLOYED=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(DEPLOYED))
from assistant import Assistant
from store import Store
from server import make_server

def prepare(root):
 root.mkdir(parents=True,exist_ok=True)
 for name in ('assistant.py','audit_intent.py','evidence_search.py','self_validation.py','understanding.py','context_memory.py','engine_worker.py','store.py','server.py','document_worker.py','language_service.py','skills_service.py','language_constraints.py','plan_reader.py','skill_head.py','command_reader.py','dialogue_service.py','meaning_solver.py','polish_matrices.py','case_frame_parser.py','writing_rules.py','grammar_matrices.py','sentence_composer.py','vector_language.py','context_causal.py','timdr_transformer.py','context_reader_service.py','compound_context.py','english_context.py','english_lexicon.py','response_language.py','conversation_intents.py','number_words.py','operand_reader.py','operand_base.py','dialogue_policy.py','conversation_encoder.py','learned_conversation.py','symbolic_functions.py','quantized_dialogue.py','time_matrix.py','request_reader.py','document_material.py','document_extract.py','document_math.py','muz_pdf_reader.py','doc_legacy_reader.ps1','.python-extra-path'):shutil.copy2(DEPLOYED/name,root/name)
 shutil.copytree(DEPLOYED/'artifacts',root/'artifacts');shutil.copytree(DEPLOYED/'data',root/'data');shutil.copytree(DEPLOYED/'modules',root/'modules');shutil.copytree(DEPLOYED/'web',root/'web')
 cfg=json.loads((DEPLOYED/'config.json').read_text());cfg['engine']=str((DEPLOYED/cfg['engine']).resolve());(root/'config.json').write_text(json.dumps(cfg))
 return root

@pytest.fixture
def app(tmp_path):return Assistant(prepare(tmp_path/'app'))

def test_notes_persist_and_are_not_sources(app):
 assert app.handle({'text':'zapamiętaj: termin = 5 listopada'})['status']=='saved'
 reopened=Assistant(app.root);r=reopened.handle({'text':'przypomnij: termin'})
 assert r['records'][0]['body']=='5 listopada' and r['records'][0]['kind']=='user_note'
 assert r['records'][0]['metadata']['status']=='user_provided'

def test_dedup_and_search_injection(tmp_path):
 s=Store(tmp_path/'m.sqlite');a=s.add('user_note','kot','notatka');assert s.add('user_note','kot','notatka')==a
 assert s.counts()=={'user_note':1};assert s.search('" OR 1=1 --')==[]

def test_history_and_facts_are_session_scoped(app):
 app.handle({'text':'hej'},'one');assert not app.store.history('two')
 app.store.facts('one',[['A',0]]);assert not app.store.facts('two')

def test_no_legacy_language_models_imported(app):
 app.handle({'text':'hej'});assert not any(n in sys.modules for n in ('si_nano_language','si_nli','qwen_language_chat','bielik_polish'))
 assert app.status()['legacy_models_loaded'] is False

def test_shared_matrix_controls_roles_and_memory_inflection(app):
 r=app.handle({'mode':'language','text':'Nie dodawaj pokrywki.'})
 assert r['constraints']=={'top':False} and r['language_analysis']['master_matrix']==1
 assert app.handle({'mode':'language','text':'Nie dodawaj pokrywkę.'})['status']=='language_partial'
 app.handle({'mode':'remember','text':'pokrywka = część pudełka'})
 assert app.handle({'mode':'memory','text':'pokrywki'})['records'][0]['title']=='pokrywka'
 import hashlib
 shared=app.engine/'code/manager/language_foundation_lexicon.json'
 assert app.status()['dictionary']['dictionary_sha256']==hashlib.sha256(shared.read_bytes()).hexdigest()

def test_facts_context_and_first_request_use_native_worker(app,monkeypatch):
 seen=[]
 def worker(request):seen.append(request);return {'answer':'fałsz','status':'core_result'}
 monkeypatch.setattr(app,'worker',worker)
 app.handle({'text':'Fakty: A=prawda; B=fałsz\nPytanie: czy A oraz B?'},'one')
 app.handle({'text':'czy A lub B?'},'one')
 assert len(seen)==2 and seen[-1]['facts']==[['A',0],['B',1]]

@pytest.mark.parametrize('facts',[[['A',True]],[['A',0],['A',1]],[['../A',0]],[],[['A',3]]])
def test_invalid_facts_stop_before_inference(app,facts):
 with pytest.raises(ValueError):app.handle({'mode':'core','text':'czy A?','facts':facts})

def test_unrecognised_request_is_not_a_fabricated_answer(app):
 r=app.handle({'text':'Zorganizuj mi wyjazd, kup bilety i opłać hotel.'});assert r['status']=='needs_clarification'

def test_local_files_require_registration(app,tmp_path):
 f=tmp_path/'private.txt';f.write_text('tajne')
 with pytest.raises(ValueError):app.handle({'mode':'read','text':str(f)})
 app.handle({'mode':'register','text':str(f)});assert app.handle({'mode':'read','text':str(f)})['answer']=='tajne'
 sibling=tmp_path/'other.txt';sibling.write_text('inne')
 with pytest.raises(ValueError):app.handle({'mode':'read','text':str(sibling)})

def test_upload_confined_and_batch_validated_before_write(app):
 result=app.upload([{'name':'../../umowa.txt','data':base64.b64encode(b'Okres wypowiedzenia wynosi 30 dni.').decode()}]);p=Path(result['files'][0]['path']);assert p.is_relative_to(app.root/'runtime/uploads')
 assert p.read_text()=='Okres wypowiedzenia wynosi 30 dni.'
 before=list((app.root/'runtime/uploads').iterdir())
 with pytest.raises(ValueError):app.upload([{'name':'valid.txt','data':'YQ=='},{'name':'bad.exe','data':'YQ=='}])
 assert before==list((app.root/'runtime/uploads').iterdir())

@pytest.mark.parametrize('files',[[],[{'name':'a.txt','data':'!notbase64!'}],[{'name':'a.py','data':'YQ=='}]])
def test_bad_uploads(app,files):
 with pytest.raises(ValueError):app.upload(files)

def test_date_arithmetic(app):
 r=app.handle({'mode':'dates','text':'Jaka data będzie 30 dni po 2026-10-18?'});assert '2026-11-17' in json.dumps(r,ensure_ascii=False)

def test_document_cites_input_and_handles_missing(app):
 uploaded=app.upload([{'name':'umowa.txt','data':base64.b64encode('Okres wypowiedzenia wynosi 30 dni.'.encode()).decode()}]);paths=[uploaded['files'][0]['path']]
 r=app.handle({'mode':'documents','text':'Ile dni wynosi okres wypowiedzenia?','paths':paths});assert '30' in r['answer'] and 'sentence' in r
 r=app.handle({'mode':'documents','text':'Ile wynosi kaucja?','paths':paths});assert r['state']=='not_found'

def test_pdf_and_docx_batch(app):
 import io,zipfile
 stream=b'BT /F1 12 Tf 50 750 Td (Okres wypowiedzenia wynosi 30 dni.) Tj ET'
 objects=[b'<< /Type /Catalog /Pages 2 0 R >>',b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 800] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',b'<< /Length '+str(len(stream)).encode()+b' >>\nstream\n'+stream+b'\nendstream',b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>']
 pdf=b'%PDF-1.4\n';offsets=[0]
 for i,obj in enumerate(objects,1):offsets.append(len(pdf));pdf+=str(i).encode()+b' 0 obj\n'+obj+b'\nendobj\n'
 xref=len(pdf);pdf+=b'xref\n0 6\n0000000000 65535 f \n'+b''.join(f'{v:010d} 00000 n \n'.encode() for v in offsets[1:])+f'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF'.encode()
 docx=io.BytesIO()
 with zipfile.ZipFile(docx,'w') as z:z.writestr('word/document.xml','<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Kwota kaucji wynosi 2000 PLN.</w:t></w:r></w:p></w:body></w:document>')
 r=app.upload([{'name':'umowa.pdf','data':base64.b64encode(pdf).decode()},{'name':'kaucja.docx','data':base64.b64encode(docx.getvalue()).decode()}]);paths=[v['path'] for v in r['files']]
 for question,expected in [('Ile dni wynosi okres wypowiedzenia?','30'),('Ile wynosi kaucja?','2000')]:
  answer=app.handle({'mode':'documents','text':question,'paths':paths});assert expected in answer['answer'] and answer.get('citation')

def test_native_core_actual(app):
 r=app.handle({'mode':'core','facts':[['A',0],['B',1]],'text':'czy A oraz B?'});assert r['answer']=='fałsz' and r['model_id'].startswith('TSI-NATIVE-H512') and r['verified'] is False

@pytest.mark.parametrize('text,expected',[('2*(7+3)^2','200'),('2^3','8'),('2**3','8'),('x/x=1','Union'),('x^2-13*x+40=0','{5, 8}')])
def test_current_math_engine(app,text,expected):assert expected in app.handle({'mode':'math','text':text})['answer']

def test_bad_calculation_is_not_accepted(app):
 for expression in ('1/0','__import__("os").getcwd()','(2+3'):
  with pytest.raises(ValueError):app.handle({'mode':'math','text':expression})

def test_http_same_origin_and_hidden_files(tmp_path):
 server=make_server(0,prepare(tmp_path/'webapp'));t=threading.Thread(target=server.serve_forever,daemon=True);t.start();url=f'http://127.0.0.1:{server.server_port}'
 try:
  def request(path,payload=None,origin=None):
   headers={'Content-Type':'application/json'}
   if origin:headers['Origin']=origin
   return urllib.request.urlopen(urllib.request.Request(url+path,data=json.dumps(payload).encode() if payload else None,headers=headers),timeout=5)
  assert json.load(request('/api/status'))['name']=='TSI'
  for origin in (None,'https://example.org'):
   with pytest.raises(urllib.error.HTTPError) as e:request('/api/message',{'text':'hej'},origin)
   assert e.value.code==403
  assert json.load(request('/api/message',{'text':'hej'},url))['status']=='ready'
  for path in ('/config.json','/runtime/memory.sqlite','/../config.json'):
   with pytest.raises(urllib.error.HTTPError) as e:request(path)
   assert e.value.code==404
 finally:server.shutdown();server.server_close();t.join(timeout=5)
