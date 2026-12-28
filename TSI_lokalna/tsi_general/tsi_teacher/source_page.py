"""One bounded public search-result page; read JSON-LD instructions as data."""
import ipaddress,json,re,socket,urllib.parse,urllib.request
from html.parser import HTMLParser

def public_url(url):
    parsed=urllib.parse.urlsplit(url)
    if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password or parsed.port not in (None,443):
        raise ValueError('A public HTTPS source is required')
    addresses=socket.getaddrinfo(parsed.hostname,443,type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError('A source must resolve only to public addresses')
    return url

class PublicRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        public_url(newurl);return super().redirect_request(req,fp,code,msg,headers,newurl)

class Page(HTMLParser):
    def __init__(self):super().__init__();self.ld=None;self.ld_parts=[];self.hidden=0;self.parts=[]
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=='script' and attrs.get('type','').casefold()=='application/ld+json':self.ld=[]
        if tag in ('script','style','noscript','nav','footer','header'):self.hidden+=1
        if not self.hidden and tag in ('p','li','h1','h2','h3'):self.parts.append('\n')
    def handle_data(self,data):
        if self.ld is not None:self.ld.append(data)
        if not self.hidden:self.parts.append(data)
    def handle_endtag(self,tag):
        if tag=='script' and self.ld is not None:self.ld_parts.append(''.join(self.ld));self.ld=None
        if tag in ('script','style','noscript','nav','footer','header'):self.hidden=max(0,self.hidden-1)

def step_text(value):
    if isinstance(value,str):return [value.strip()] if value.strip() else []
    if isinstance(value,list):return [s for item in value for s in step_text(item)]
    if isinstance(value,dict):
        if value.get('itemListElement'):return step_text(value['itemListElement'])
        return step_text(value.get('text',''))
    return []

def extract(html):
    page=Page();page.feed(html)
    def nodes(value,depth=0):
        if depth>16:return
        if isinstance(value,list):
            for item in value:yield from nodes(item,depth+1)
        elif isinstance(value,dict):
            yield value
            if '@graph' in value:yield from nodes(value['@graph'],depth+1)
    for raw in page.ld_parts:
        try:data=json.loads(raw)
        except (ValueError,RecursionError):continue
        for node in nodes(data):
            types=node.get('@type',[]);types=[types] if isinstance(types,str) else types
            if not isinstance(types,list) or not set(types)&{'Recipe','HowTo'}:continue
            steps=step_text(node.get('recipeInstructions') or node.get('step'))
            if not steps:continue
            lines=[str(node.get('name',''))]
            ingredients=node.get('recipeIngredient',[])
            if isinstance(ingredients,list):lines += [str(v) for v in ingredients[:32]]
            lines += [str(i+1)+'. '+step for i,step in enumerate(steps[:24])]
            return dict(answer='\n'.join(lines)[:8000],content_kind='structured_procedure',steps=len(steps),excerpt=True)
    body='\n'.join(' '.join(p.split()) for p in ''.join(page.parts).splitlines() if p.strip())
    return dict(answer=body[:8000],content_kind='page_excerpt',excerpt=True)

def read_result(url):
    public_url(url)
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),PublicRedirect())
    request=urllib.request.Request(url,headers={'User-Agent':'TSI-local/1.0 (read-only source)','Accept-Encoding':'identity'})
    with opener.open(request,timeout=6) as response:
        if response.headers.get_content_type() not in ('text/html','application/xhtml+xml','text/plain'):raise ValueError('Unsupported source content')
        raw=response.read(1000001)
        if len(raw)>1000000:raise ValueError('Source exceeds one megabyte')
        html=raw.decode(response.headers.get_content_charset() or 'utf-8',errors='replace')
        return dict(extract(html),url=response.url)
