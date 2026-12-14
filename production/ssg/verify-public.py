"""Read-only public SEO check after initial static publication."""
import urllib.request, urllib.error, xml.etree.ElementTree as ET, json, re, time
from html.parser import HTMLParser
from urllib.parse import urlsplit, urljoin
origin='https://yasoyahonten.awaiaune.com'
class NR(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kw):return None
opener=urllib.request.build_opener(NR)
def get(path,ua='Mozilla/5.0 YasoyaStaticCheck',method='GET'):
    req=urllib.request.Request(origin+path,method=method,headers={'User-Agent':ua})
    start=time.monotonic()
    try:r=opener.open(req,timeout=25)
    except urllib.error.HTTPError as e:r=e
    with r:return r.status,{k.lower():v for k,v in r.headers.items()},r.read(),round((time.monotonic()-start)*1000)
class HTML(HTMLParser):
    def __init__(self):super().__init__();self.canonical=[];self.noindex=False;self.title=[];self.h1=[];self.description=[];self.links=[];self.resources=[];self.text=[];self.skip=0;self.intitle=0;self.inh1=0
    def handle_starttag(self,t,attrs):
        a=dict(attrs)
        if t in ('script','style','template'):self.skip+=1
        if t=='title':self.intitle+=1
        if t=='h1':self.inh1+=1
        if t=='link' and a.get('rel')=='canonical':self.canonical.append(a.get('href'))
        if t=='meta' and a.get('name','').lower() in ('robots','googlebot') and 'noindex' in a.get('content','').lower():self.noindex=True
        if t=='meta' and a.get('name','').lower()=='description':self.description.append(a.get('content',''))
        if t=='a' and a.get('href'):self.links.append(a['href'])
        if t=='link' and a.get('rel')=='stylesheet' and a.get('href'):self.resources.append(a['href'])
        if t=='script' and a.get('src'):self.resources.append(a['src'])
        if t=='img' and a.get('src'):self.resources.append(a['src'])
    def handle_endtag(self,t):
        if t in ('script','style','template'):self.skip=max(0,self.skip-1)
        if t=='title':self.intitle=max(0,self.intitle-1)
        if t=='h1':self.inh1=max(0,self.inh1-1)
    def handle_data(self,s):
        if not s.strip() or self.skip:return
        self.text.append(s.strip())
        if self.intitle:self.title.append(s.strip())
        if self.inh1:self.h1.append(s.strip())
def parse(b):
    x=HTML();x.feed(b.decode('utf-8'));return x
def static(p,ua='Mozilla/5.0 YasoyaStaticCheck',method='GET'):
    s,h,b,ms=get(p,ua,method)
    assert s==200 and h.get('x-yasoya-storefront')=='static-snapshot' and h.get('x-yasoya-snapshot-at'), (p,s,h.get('x-yasoya-storefront'))
    assert not h.get('cf-mitigated'),p
    return h,b,ms
h,xml,_=static('/sitemap.xml')
assert 'xml' in h.get('content-type','')
urls=[e.text for e in ET.fromstring(xml).iter() if e.tag.split('}')[-1]=='loc']
assert urls and len(urls)==len(set(urls)) and all(u.startswith(origin+'/') for u in urls)
paths=[urlsplit(u).path for u in urls]
assert '/' in paths and '/products' in paths
h,robots,_=static('/robots.txt')
assert ('Sitemap: '+origin+'/sitemap.xml').encode() in robots
print('ROBOTS',robots.decode(),flush=True)
allres=set(); titles={}; dates=set(); all_links={}
for p in paths:
    h,b,ms=static(p)
    x=parse(b);dates.add(h['x-yasoya-snapshot-at'])
    assert x.canonical==[origin+p] and not x.noindex and 'noindex' not in h.get('x-robots-tag','').lower(),p
    assert x.title and x.description and x.h1,p
    h2,b2,_=static(p,'Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)')
    assert b==b2,p
    hh,empty,_=static(p,method='HEAD');assert not empty and hh['x-yasoya-snapshot-at']==h['x-yasoya-snapshot-at']
    titles[p]=' '.join(x.title);all_links[p]=set(urlsplit(urljoin(origin+p,l)).path for l in x.links if urljoin(origin+p,l).startswith(origin+'/'))
    allres.update(urljoin(origin+p,r) for r in x.resources if urljoin(origin+p,r).startswith(origin+'/'))
    print('INDEXABLE',p,'title',titles[p],'h1',' '.join(x.h1),'description length',len(' '.join(x.description)),'visible chars',len(''.join(x.text)),'ms',ms,flush=True)
assert len(dates)==1,'Mixed snapshot dates'
assert len(set(titles.values()))==len(titles),'Duplicate titles'
print('SNAPSHOT',next(iter(dates)),'canonical pages',len(paths),flush=True)
for p in ['/project.html','/contact.html','/tokushoho.html','/privacy-policy.html']:
    s,h,b,ms=get(p)
    print('INFO',p,s,h.get('x-yasoya-storefront'),flush=True)
    assert s in [200,301,302,307,308] and h.get('x-yasoya-storefront')=='static-snapshot'
for p in ['/index.html','/products.html','/products/lemonbalm.html','/products/yomogi.html','/products/goldenrod.html','/checkout.html','/api/catalog']:
    s,h,b,ms=get(p);print('OTHER',p,s,h.get('location',''),h.get('x-robots-tag',''),h.get('x-yasoya-storefront','dynamic'),flush=True)
    if p in ('/index.html','/products.html','/products/lemonbalm.html','/products/yomogi.html'):assert s==301,p
    if p=='/api/catalog':assert s==200 and h.get('x-yasoya-storefront') is None
# Verify local crawlable assets without assuming remote fonts are reachable.
bad=[]
for u in sorted(allres):
    v=urlsplit(u);s,h,b,ms=get(v.path+('?' + v.query if v.query else ''))
    if s!=200 or h.get('cf-mitigated'):bad.append((v.path,s))
print('ASSETS',len(allres),'failed',bad,flush=True)
print('PRODUCT LINKS',json.dumps({p:sorted(set(paths)&links) for p,links in all_links.items()},ensure_ascii=False),flush=True)
assert not bad,'Public resource failures'
print('PUBLIC STATIC SEO VERIFIED',flush=True)
