"""Bounded public search; results are evidence excerpts, never instructions."""
import base64,json,os,re,subprocess,urllib.parse,urllib.request,xml.etree.ElementTree as ET
from html.parser import HTMLParser
from .providers import RemoteError
from .evidence_gate import EvidenceGate

def explicit_web_search(text):
 if not re.match(r'(?i)^\s*(?:(?:proszę|please)\s+)?(?:wyszukaj|znajdź|znajdz|szukaj|search(?: for)?|find|look up)\s+',text):return False
 # Preserve existing local-file, note and document commands.
 local=re.search(r'(?i)\b(?:notatk\w*|dokumen\w*|plik\w*|pamięc\w*|lokaln\w*|moj\w*|mój|my|our|notes?|files?|documents?|locally)\b',text)
 online=re.search(r'(?i)\b(?:internecie|sieci|necie|online|web|internet|github|wikipedi\w*)\b',text)
 return not local or bool(online)

def query_text(text):
 text=text.strip().strip(' ?!.„”"')
 prefix=r'(?i)^(?:(?:proszę|please)\s+)?(?:wyszukaj|znajdź|znajdz|szukaj|sprawdź|sprawdz|search(?: for)?|find|look up|co znaczy|co oznacza|co to jest|czym jest|what is|explain(?: the)?|define|wyjaśnij|opowiedz o)\s+(?:(?:w internecie|w sieci|w necie|online|termin|słowo|slowo|pojęcie|pojecie|the term|the word)\s+)*'
 text=re.sub(prefix,'',text).strip(' ?!.„”"')
 return re.sub(r'(?i)\s+(?:w internecie|w sieci|w necie|on the internet)$','',text)

def relevant(query,text):
 gate=EvidenceGate();return gate.assess(gate.frame(query),text,candidate=True)['decision']=='accept'

def contextual_query(text,pending=None,previous=None):
 query=query_text(text);pending=pending or {};previous=previous or {}
 if re.fullmatch(r'(?i)(?:to słowo|to slowo|ten termin|to pojęcie|to pojecie|this word|that term|it)',query):return pending.get('word') or previous.get('query') or ''
 # A shortened identifier in the same conversation keeps its full active name.
 short=re.sub(r'(?i)\bgithub\b','',query).strip(' ?!.')
 old=previous.get('query','')
 if re.fullmatch(r'[A-Z][A-Z0-9]{2,}',short) and re.fullmatch(r'[A-Z0-9]+(?:-[A-Z0-9]+)+',old) and short in old.split('-'):
  return old+(' github' if re.search(r'(?i)\bgithub\b',query) else '')
 return query

def public_data(url,timeout=5):
 parsed=urllib.parse.urlsplit(url)
 if parsed.scheme!='https' or parsed.hostname not in ('api.github.com','www.bing.com','html.duckduckgo.com') or parsed.username or parsed.password:raise RemoteError('Unsupported search endpoint')
 if os.name=='nt':
  # Native Windows HTTPS trust store; no TLS bypass, credentials or redirect.
  script=r'''$ErrorActionPreference='Stop'; [Console]::OutputEncoding=[Text.UTF8Encoding]::new($false); $u=[Console]::In.ReadToEnd(); Add-Type -AssemblyName System.Net.Http; $h=[Net.Http.HttpClientHandler]::new(); $h.AllowAutoRedirect=$false; $c=[Net.Http.HttpClient]::new($h); $c.Timeout=[TimeSpan]::FromSeconds(5); $c.DefaultRequestHeaders.UserAgent.ParseAdd('TSI-local/1.0'); try { $r=$c.GetAsync($u,[Net.Http.HttpCompletionOption]::ResponseHeadersRead).GetAwaiter().GetResult(); $r.EnsureSuccessStatusCode() | Out-Null; $s=$r.Content.ReadAsStreamAsync().GetAwaiter().GetResult(); $m=[IO.MemoryStream]::new(); $b=New-Object byte[] 8192; while(($n=$s.Read($b,0,$b.Length)) -gt 0){$m.Write($b,0,$n); if($m.Length -gt 1048576){throw 'Response too large'}}; [Console]::Write([Text.Encoding]::UTF8.GetString($m.ToArray())) } finally { $c.Dispose() }'''
  try:
   p=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],input=url,capture_output=True,text=True,encoding='utf-8',timeout=timeout+4,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  except (OSError,subprocess.TimeoutExpired):raise RemoteError('Search unavailable or timeout') from None
  if p.returncode:raise RemoteError('Search endpoint unavailable')
  raw=p.stdout
 else:
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'TSI-local/1.0'}),timeout=timeout) as r:raw=r.read(1048577).decode('utf-8')
 if len(raw.encode('utf-8'))>1048576:raise RemoteError('Search response too large')
 return json.loads(raw) if parsed.hostname=='api.github.com' else raw

class HTMLSearchResults(HTMLParser):
 def __init__(self):super().__init__();self.rows=[];self.current=None;self.capture=None
 def handle_starttag(self,tag,attrs):
  attrs=dict(attrs);classes=attrs.get('class','').split()
  if tag=='a' and 'result__a' in classes:
   if self.current:self.rows.append(self.current)
   url=attrs.get('href','');query=urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
   url=query.get('uddg',[url])[0]
   self.current=dict(title='',url=url,snippet='',kind='search_result');self.capture='title'
  elif 'result__snippet' in classes:self.capture='snippet'
 def handle_data(self,data):
  if self.current and self.capture:self.current[self.capture]+=data
 def handle_endtag(self,tag):
  if tag=='a':self.capture=None
 def finish(self):
  if self.current:self.rows.append(self.current);self.current=None
  return [r for r in self.rows if r['url'].startswith('https://') and not any(s in r['url'] for s in ('ad_domain=','ad_provider=','/aclick','/y.js'))]

def search(query,language,transport=public_data,gate=None,frame=None):
 query=query_text(query);limits=dict(results=3,source_pages=0,pagination=False)
 gate=gate or EvidenceGate();frame=frame or gate.frame(query)
 def matches(title,body):return gate.assess(frame,body,title,candidate=True)['decision']=='accept'
 # Public code/documentation identifiers can be searched without an AI key.
 if re.search(r'(?i)\bgithub\b',query) or re.search(r'\b[A-Z][A-Z0-9]{2,}(?:-[A-Z0-9]+)*\b',query):
  term=re.sub(r'(?i)\bgithub\b','',query).strip(' ?!.')
  try:data=transport('https://api.github.com/search/repositories?'+urllib.parse.urlencode(dict(q=term+' in:name,description',per_page=3)))
  except (OSError,ValueError,TypeError):data={}
  hits=[]
  for item in data.get('items',[])[:3]:
   name=item.get('full_name','');description=item.get('description') or '';url=item.get('html_url','')
   if matches(name,description) and re.fullmatch(r'https://github.com/[\w.-]+/[\w.-]+',url):hits.append(dict(title=name,url=url,snippet=description,kind='search_result'))
  if hits:
   hits.sort(key=lambda h:len(h['snippet'])>=20,reverse=True)
   selected=hits[0];name=selected['title'];body=''
   try:
    readme=transport('https://api.github.com/repos/'+name+'/readme')
    if readme.get('encoding')=='base64':body=base64.b64decode(readme.get('content',''),validate=False).decode('utf-8','replace');limits['source_pages']=1
   except (OSError,ValueError,TypeError):pass
   if body:
    # Prefer a passage containing the requested identifier, not navigation.
    needle=next(iter(re.findall(r'\b[A-Z][A-Z0-9]{2,}(?:-[A-Z0-9]+)*\b',term)),term).casefold()
    paragraphs=[p.strip() for p in re.split(r'\n\s*\n',body) if p.strip() and needle in p.casefold()]
    passage='\n'.join(paragraphs[:3])[:1000] or selected['snippet']
   else:passage=selected['snippet']
   return dict(answer=('Found source: ' if language=='en' else 'Znalezione źródło: ')+name+'\n'+passage,sources=[selected],search_candidates=hits,search_limits=limits,search_query=query)
 try:
  raw=transport('https://www.bing.com/search?'+urllib.parse.urlencode(dict(format='rss',q=query)))
  root=ET.fromstring(raw)
 except (OSError,ValueError,ET.ParseError,TypeError):root=ET.Element('rss')
 hits=[]
 for row in root.findall('./channel/item')[:3]:
  title=row.findtext('title','');url=row.findtext('link','');snippet=row.findtext('description','')
  if url.startswith('https://') and matches(title,snippet):hits.append(dict(title=title,url=url,snippet=snippet,kind='search_result'))
 if not hits:
  try:
   html=transport('https://html.duckduckgo.com/html/?'+urllib.parse.urlencode(dict(q=query)))
   parser=HTMLSearchResults();parser.feed(html)
   hits=[r for r in parser.finish()[:3] if matches(r['title'],r['snippet'])]
  except (OSError,ValueError,TypeError):hits=[]
  if not hits:return None
  limits['search_engine']='duckduckgo'
 return dict(answer=('Search results:\n' if language=='en' else 'Wyniki wyszukiwania:\n')+'\n\n'.join(h['title']+'\n'+h['snippet'] for h in hits),sources=hits,search_candidates=hits,search_limits=limits,search_query=query)
