import json,os,tempfile,unittest,urllib.parse
from pathlib import Path
from .providers import build,parse,RemoteError
from .service import TeacherService
from .keys import Keys
class FakeKeys:
 def __init__(self,present=False):self.saved={'gemini':'test-secret','openai':'test-secret','anthropic':'test-secret'} if present else {}
 def present(self,p):return p in self.saved
 def get(self,p):return self.saved.get(p,'')
 def save(self,p,k):self.saved[p]=k
 def clear(self,p):self.saved.pop(p,None)
ANSWER={'answer':'Przykład odpowiedzi.','sources':[],'examples':['Przykład.']}
def provider_reply(provider):
 text=json.dumps(ANSWER)
 if provider=='gemini':return {'candidates':[{'finishReason':'STOP','content':{'parts':[{'text':text}]}}]}
 if provider=='openai':return {'status':'completed','output':[{'type':'message','content':[{'type':'output_text','text':text}]}]}
 return {'stop_reason':'end_turn','content':[{'type':'text','text':text}]}
class TeacherTests(unittest.TestCase):
 def setUp(self):self.temp=tempfile.TemporaryDirectory();self.calls=[]
 def tearDown(self):self.temp.cleanup()
 def service(self,transport,keys=None):return TeacherService(self.temp.name,offline=lambda q,l:dict(answer='Lokalna podpowiedź: '+q,sources=[]),transport=transport,keys=keys or FakeKeys())
 def wiki(self,url,*args,**kw):
  self.calls.append(url)
  if 'generator=search' in url:return {'query':{'pages':{'1':{'pageid':1,'title':'Fotosynteza','index':1,'fullurl':'https://pl.wikipedia.org/wiki/Fotosynteza'}}}}
  return {'query':{'pages':{'1':{'title':'Fotosynteza','extract':'Rośliny wykorzystują energię światła.','fullurl':'https://pl.wikipedia.org/wiki/Fotosynteza'}}}}
 def test_no_configured_ai_skips_ai_and_uses_wiki(self):
  s=self.service(self.wiki);out=s.ask('Fotosynteza');self.assertEqual(out['status'],'knowledge_source_answer');self.assertEqual(len(self.calls),2);self.assertTrue(all('wikipedia.org' in u for u in self.calls));self.assertEqual(out['search_limits']['source_pages'],1)
 def test_offline_makes_no_network_attempt(self):
  def fail(*a,**k):self.fail('Network attempted offline')
  s=self.service(fail,FakeKeys(True));s.save(dict(online=False));self.assertEqual(s.ask('pytanie')['status'],'offline_suggestion')
 def test_private_context_does_not_leave_computer(self):
  def fail(*a,**k):self.fail('Private material sent')
  self.assertEqual(self.service(fail,FakeKeys(True)).ask('prywatne',private=True)['status'],'offline_suggestion')
 def test_network_failure_provides_related_offline_hint(self):
  def fail(*a,**k):raise RemoteError('Unavailable')
  out=self.service(fail).ask('problem');self.assertEqual(out['status'],'offline_suggestion');self.assertIn('problem',out['answer'])
 def test_wiki_no_result_uses_search(self):
  def transport(url,*a,**k):return {'AbstractText':'Krótka informacja','AbstractURL':'https://example.org/source'} if 'duckduckgo' in url else {}
  out=self.service(transport).ask('temat');self.assertEqual(out['sources'][0]['kind'],'search_excerpt')
 def test_sponsored_result_not_used(self):
  def transport(url,*a,**k):return {'Sponsored':True,'AbstractText':'Reklama','AbstractURL':'https://example.org/ad'} if 'duckduckgo' in url else {}
  self.assertEqual(self.service(transport).ask('temat')['status'],'offline_suggestion')
 def test_all_three_provider_protocols(self):
  for provider in ('gemini','openai','anthropic'):
   with self.subTest(provider=provider):
    def transport(url,payload=None,headers=None,**kw):
     self.assertIsNotNone(payload);self.assertNotIn('test-secret',url);return provider_reply(provider)
    s=self.service(transport,FakeKeys(True));s.save(dict(provider=provider,model='model-test'));out=s.ask('Wyjaśnij pojęcie');self.assertEqual(out['status'],'teacher_consultation');self.assertEqual(out['knowledge_state'],'pending_review');self.assertFalse(out['weights_changed'])
 def test_provider_error_falls_back_to_wiki(self):
  def transport(url,payload=None,headers=None,**kw):
   if payload is not None:raise RemoteError('HTTP 429')
   return self.wiki(url)
  self.assertEqual(self.service(transport,FakeKeys(True)).ask('Fotosynteza')['status'],'knowledge_source_answer')
 def test_budget_prevents_another_ai_call(self):
  counts=[]
  def transport(url,payload=None,headers=None,**kw):
   if payload is not None:counts.append(1);return provider_reply('gemini')
   return self.wiki(url)
  s=self.service(transport,FakeKeys(True));s.save(dict(daily_limit=1));s.ask('pierwsze');out=s.ask('drugie');self.assertEqual(len(counts),1);self.assertEqual(out['status'],'knowledge_source_answer')
 def test_truncated_ai_answer_is_rejected(self):
  d=provider_reply('gemini');d['candidates'][0]['finishReason']='MAX_TOKENS'
  with self.assertRaises(RemoteError):parse('gemini',d)
 def test_pending_not_exported_and_approval_requires_note(self):
  s=self.service(lambda *a,**k:provider_reply('gemini'),FakeKeys(True));out=s.ask('pytanie');self.assertEqual(s.manage({'action':'export'})['records'],[])
  with self.assertRaises(ValueError):s.review(out['lesson_id'],'approved_by_user','')
  s.review(out['lesson_id'],'approved_by_user','Sprawdzono w podręczniku');s.save(dict(online=False));self.assertEqual(s.ask('pytanie')['status'],'approved_local_knowledge');self.assertEqual(s.ask('pytanie','en')['status'],'offline_suggestion');self.assertEqual(len(s.manage({'action':'export'})['records']),1)
 def test_model_list_without_key_does_not_connect(self):
  def fail(*a,**k):self.fail('Attempt with no key')
  self.assertEqual(self.service(fail).manage(dict(action='models',provider='gemini'))['models'],[])
 def test_key_not_in_plain_settings(self):
  s=self.service(self.wiki);s.save(dict(key='test-secret'));self.assertNotIn('test-secret',s.settings.read_text())
 def test_no_pagination_and_only_one_article(self):
  s=self.service(self.wiki);out=s.ask('Fotosynteza');self.assertEqual(len(self.calls),2);self.assertFalse(out['search_limits']['pagination']);self.assertTrue('gsrlimit=3' in self.calls[0]);self.assertTrue('pageids=1' in self.calls[1])
 def test_model_identifier_cannot_redirect_key(self):
  with self.assertRaises(ValueError):build('gemini','../evil','test-secret','q','pl')
 @unittest.skipUnless(os.name=='nt','Windows DPAPI')
 def test_dpapi_key_roundtrip(self):
  keys=Keys(Path(self.temp.name)/'keys');keys.save('gemini','dummy-test-key-only');self.assertNotIn(b'dummy-test-key-only',keys.path('gemini').read_bytes());self.assertEqual(keys.get('gemini'),'dummy-test-key-only');keys.clear('gemini');self.assertFalse(keys.path('gemini').exists())
if __name__=='__main__':unittest.main()
