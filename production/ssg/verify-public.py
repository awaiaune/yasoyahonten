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
print('SITEMAP_URLS',json.dumps(urls,ensure_ascii=False),flush=True)
assert set(['/','/products','/products/lemonbalm10.html','/products/yomogi10.html','/project.html']).issubset(paths),'Expected public pages missing from sitemap'
h,robots,_=static('/robots.txt')
assert ('Sitemap: '+origin+'/sitemap.xml').encode() in robots
print('ROBOTS',robots.decode(),flush=True)
allres=set(); titles={}; dates=set(); all_links={}
for p in paths:
    h,b,ms=static(p)
    x=parse(b);dates.add(h['x-yasoya-snapshot-at'])
    assert x.canonical==[origin+p] and not x.noindex and 'noindex' not in h.get('x-robots-tag','').lower(),p
    assert x.title and x.description and x.h1,p
    if p in ('/','/project.html'):assert '愛知県西尾市' in ''.join(x.text),p
    if p=='/project.html':assert '収穫した葉は自然乾燥させ、選別してお届けしています。' in ''.join(x.text),p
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
    assert s==200 and h.get('x-yasoya-storefront')=='static-snapshot'
    assert parse(b).canonical==[origin+p],p
    for alias in (p[:-5],p[:-5]+'/',p+'/'):
        rs,rh,_,_=get(alias)
        assert rs==301 and rh.get('location')==origin+p,(alias,rs,rh.get('location'))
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


# Expanded URL normalization audit: observe first, do not alter the storefront.
import hashlib
def inspect_url(url, agent='Mozilla/5.0 YasoyaStaticCheck'):
    trail=[]
    for _ in range(8):
        req=urllib.request.Request(url,headers={'User-Agent':agent,'Cache-Control':'no-cache'})
        try: res=opener.open(req,timeout=15)
        except urllib.error.HTTPError as e: res=e
        except (urllib.error.URLError,TimeoutError) as e:
            return trail, None, {}, b'', str(e)
        with res:
            status=res.status
            headers={k.lower():v for k,v in res.headers.items()}
            body=res.read()
        trail.append({'url':url,'status':status,'location':headers.get('location','')})
        if status not in (301,302,303,307,308) or not headers.get('location'):
            return trail,status,headers,body,None
        target=urljoin(url,headers['location'])
        if target in [entry['url'] for entry in trail]:
            return trail,status,headers,body,'redirect loop'
        if urlsplit(target).hostname not in ('yasoyahonten.awaiaune.com','awaiaune.com','www.awaiaune.com'):
            return trail,status,headers,body,'external redirect not followed'
        url=target
    return trail,status,headers,body,'too many redirects'

print('EXPANDED URL AUDIT',flush=True)
groups={
    'home':['/','/index.html'],
    'shop':['/products','/products/','/products.html'],
    'lemonbalm':['/products/lemonbalm10.html','/products/lemonbalm10','/products/lemonbalm10/','/products/lemonbalm.html','/products/lemonbalm','/products/lemonbalm/'],
    'yomogi':['/products/yomogi10.html','/products/yomogi10','/products/yomogi10/','/products/yomogi.html','/products/yomogi','/products/yomogi/'],
    'retired':['/products/goldenrod.html','/products/goldenrod','/products/goldenrod/'],
    'story':['/project.html','/project','/project/'],
    'contact':['/contact.html','/contact'],
    'legal':['/tokushoho.html','/tokushoho','/privacy-policy.html','/privacy-policy'],
    'missing':['/seo-audit-nonexistent-20261217']
}
for group, variants in groups.items():
    for p in variants:
        trail,status,headers,body,error=inspect_url(origin+p)
        x=parse(body) if status==200 and 'text/html' in headers.get('content-type','') else None
        result={'group':group,'path':p,'trail':trail,'final_status':status,'error':error,
                'canonical':x.canonical if x else [],
                'noindex':bool((x and x.noindex) or 'noindex' in headers.get('x-robots-tag','').lower()),
                'title':' '.join(x.title) if x else '',
                'snapshot':headers.get('x-yasoya-storefront',''),
                'html_sha256':hashlib.sha256(body).hexdigest() if x else '',
                'content_chars':len(''.join(x.text)) if x else 0}
        print('URL_AUDIT',json.dumps(result,ensure_ascii=False),flush=True)
        if x and p in ('/','/products','/products/lemonbalm10.html','/products/yomogi10.html','/project.html'):
            print('PUBLIC_TEXT',p,' '.join(x.text)[:3500],flush=True)
            internal=sorted(set(urljoin(origin+p,l) for l in x.links if urlsplit(urljoin(origin+p,l)).hostname==urlsplit(origin).hostname))
            print('INTERNAL_LINKS',p,json.dumps(internal,ensure_ascii=False),flush=True)
for u in ('http://yasoyahonten.awaiaune.com/','https://awaiaune.com/'):
    trail,status,headers,body,error=inspect_url(u)
    x=parse(body) if status==200 and 'text/html' in headers.get('content-type','') else None
    links=sorted(set(urljoin(trail[-1]['url'],l) for l in x.links if urlsplit(urljoin(trail[-1]['url'],l)).hostname=='yasoyahonten.awaiaune.com')) if x else []
    print('EXTERNAL_AUDIT',json.dumps({'url':u,'trail':trail,'status':status,'error':error,'canonical':x.canonical if x else [],'shop_links':links},ensure_ascii=False),flush=True)
print('EXPANDED AUDIT COMPLETE (observations only; no production writes)',flush=True)


# Inspect existing production markup and styles, not the retired root assets.
print('RENDERING AND STRUCTURED DATA AUDIT',flush=True)
for p in paths:
    s,h,b,_=get(p)
    raw=b.decode()
    structured=[]
    for m in re.finditer(r'<script\b[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script\s*>',raw,re.I|re.S):
        try:
            obj=json.loads(m.group(1))
            if isinstance(obj,dict):
                structured.append({k:obj[k] for k in ('@type','name','description','image','offers','url') if k in obj})
        except ValueError as e:structured.append({'parse_error':str(e)})
    viewport=re.findall(r'<meta\b[^>]*name=["\']viewport["\'][^>]*>',raw,re.I)
    print('RENDER_MARKUP',p,json.dumps({'viewport':viewport,'structured':structured,'csp':h.get('content-security-policy','')},ensure_ascii=False),flush=True)
    for u in sorted(set(urljoin(origin+p,x) for x in parse(b).resources)):
        if urlsplit(u).path.endswith('.css') and urlsplit(u).hostname==urlsplit(origin).hostname:
            v=urlsplit(u)
            st,hh,css,_=get(v.path+('?' +v.query if v.query else ''))
            if st!=200:continue
            if p=='/' or 'managed-product' in v.path:
                content=css.decode(errors='replace')
                matches=[]
                for rule in re.finditer(r'([^{}]{1,260})\{([^{}]{0,2000})\}',content):
                    sel,props=rule.groups()
                    if re.search(r'\b(?:min-|max-)?height\s*:[^;}]*(?:vh|svh|dvh)|\bfont-size\s*:[^;}]*(?:vh|vw)|\bopacity\s*:\s*0(?:[;\s]|$)',props,re.I):
                        matches.append((sel.strip()[-160:],props.strip()[:250]))
                print('RENDER_CSS',v.path,json.dumps(matches[:45],ensure_ascii=False),flush=True)
print('RENDERING AUDIT COMPLETE',flush=True)
