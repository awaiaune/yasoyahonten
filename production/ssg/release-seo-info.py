"""One authorized cutover of both existing Workers. No R2 object writes here.
Initial snapshot publication requires the authenticated admin button.
"""
import os, json, pathlib, hashlib, email.parser, email.policy, urllib.request, urllib.error, uuid, time
from html.parser import HTMLParser
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit

account=os.environ['CF_ACCOUNT_ID']
token=os.environ['CF_API_TOKEN']
root='https://api.cloudflare.com/client/v4/accounts/'+account+'/workers/scripts/'
origin='https://yasoyahonten.awaiaune.com'
admin_origin='https://admin.awaiaune.com'
names={'yasoya-honten-payments':('e4b7c071-9636-4101-bda5-018f58938a70','storefront-worker.js',43),
       'yasoya-honten-admin':('d181d5ab-36ea-44aa-9e26-502fbcccd3cb','admin-worker.js',6)}
extras=[{'name':'STOREFRONT_SNAPSHOTS','type':'r2_bucket','bucket_name':'yasoya-storefront-snapshots'},
        {'name':'STOREFRONT_STATIC_BUILD','type':'plain_text','text':'1'},
        {'name':'STOREFRONT_STATIC_READ','type':'plain_text','text':'1'}]
out=pathlib.Path('report');out.mkdir(exist_ok=True)
receipt={'state':'preflight','workers':{},'checks':[]}
def save():
    (out/'static-release.json').write_text(json.dumps(receipt,indent=2,ensure_ascii=False))
def api(name,path,data=None,ctype='application/json',raw=False):
    req=urllib.request.Request(root+name+path,headers={'Authorization':'Bearer '+token,'Content-Type':ctype},
        data=json.dumps(data).encode() if isinstance(data,dict) else data,method='POST' if data is not None else 'GET')
    try:
        with urllib.request.urlopen(req,timeout=60) as r:
            if raw:return r.headers['content-type'],r.read()
            j=json.load(r)
    except urllib.error.HTTPError as e:
        # Do not print binding values or raw Cloudflare error messages.
        try: codes=[v.get('code') for v in json.loads(e.read()).get('errors',[])]
        except Exception: codes=[]
        raise RuntimeError('Cloudflare HTTP %s codes %s at %s %s'%(e.code,codes,name,path)) from None
    if not j.get('success'):raise RuntimeError('Cloudflare rejected '+name+path)
    return j['result']
def active(name):
    d=api(name,'/deployments')['deployments'][0]['versions']
    assert len(d)==1 and d[0]['percentage']==100, 'Unexpected active deployment'
    return d[0]['version_id']
def bindings(v):
    b=v['resources']['bindings'];return b.get('bindings',b.get('items',[])) if isinstance(b,dict) else b
def bmap(v):return {b['name']:b for b in bindings(v)}
def config(v):return {k:v.get(k) for k in ['logpush','tail_consumers','observability','tags','usage_model','placement','limits','compatibility_date','compatibility_flags','assets']}
def runtime(v):
    return {k:{f:v['resources'].get(k,{}).get(f) for f in ['named_handlers','compatibility_date','compatibility_flags','exports','migration_tag','limits','usage_model']} for k in ['script','script_runtime']}
def activate(name,vid):
    try:api(name,'/deployments',{'strategy':'percentage','versions':[{'version_id':vid,'percentage':100}]})
    except Exception:
        if active(name)!=vid:raise
    assert active(name)==vid
def sha(b):return hashlib.sha256(b).hexdigest()
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
opener=urllib.request.build_opener(NoRedirect)
def public(path,method='GET',host=origin,ua='Mozilla/5.0 YasoyaStaticCheck'):
    req=urllib.request.Request(host+path,method=method,headers={'User-Agent':ua,'Cache-Control':'no-cache'})
    try:r=opener.open(req,timeout=25)
    except urllib.error.HTTPError as e:r=e
    with r:return {'status':r.status,'headers':{k.lower():v for k,v in r.headers.items()},'body':r.read()}
class HTML(HTMLParser):
    def __init__(self):super().__init__();self.text=[];self.canonical=[];self.noindex=False;self.skip=0
    def handle_starttag(self,t,attrs):
        a=dict(attrs)
        if t in ['script','style','template']:self.skip+=1
        if t=='link' and a.get('rel')=='canonical':self.canonical.append(a.get('href'))
        if t=='meta' and a.get('name','').lower() in ['robots','googlebot'] and 'noindex' in a.get('content','').lower():self.noindex=True
    def handle_endtag(self,t):
        if t in ['script','style','template']:self.skip=max(0,self.skip-1)
    def handle_data(self,s):
        if not self.skip and s.strip():self.text.append(s.strip())
def html(r):
    h=HTML();h.feed(r['body'].decode());return h
def indexable(path,r):
    assert r['status']==200 and 'text/html' in r['headers'].get('content-type',''),path
    h=html(r);assert h.canonical==[origin+path] and not h.noindex and 'noindex' not in r['headers'].get('x-robots-tag','').lower() and not r['headers'].get('cf-mitigated'),path
def same(path,a,b):
    assert a['status']==b['status'], 'status changed '+path
    for k in ['content-type','content-security-policy','x-robots-tag','location']:
        assert a['headers'].get(k)==b['headers'].get(k), 'header changed '+path+' '+k
    if a['status']==200:
        if 'text/html' in a['headers'].get('content-type',''):
            assert html(a).text==html(b).text, 'visible text changed '+path
        else:assert a['body']==b['body'], 'body changed '+path
def prepare(name,baseline,module,count,add):
    assert active(name)==baseline,'Unexpected active version: '+name
    old=api(name,'/versions/'+baseline);cfg=config(api(name,'/settings'));oldmap=bmap(old)
    assert len(oldmap)==count and 'ASSETS' in oldmap,'Baseline bindings mismatch'
    listing=api(name,'/versions?per_page=1');items=listing.get('items',listing.get('versions',[])) if isinstance(listing,dict) else listing
    assert items[0]['id']==baseline,'Unexpected staged version; do not overwrite'
    ctype,raw=api(name,'/content/v2',raw=True)
    msg=email.parser.BytesParser(policy=email.policy.default).parsebytes(('Content-Type: '+ctype+'\r\nMIME-Version: 1.0\r\n\r\n').encode()+raw)
    assert msg.is_multipart(),'Worker module missing'
    parts=[]
    for p in msg.iter_parts():
        n=p.get_param('name',header='content-disposition');d=p.get_payload(decode=True)
        assert n and d is not None
        parts.append((n,d,p.get_content_type(),p.get_filename() or n))
    base=pathlib.Path('production',module).read_bytes()
    matches=[p for p in parts if sha(p[1])=='9635d895d77365aad8814fdd8c7265e1ef08149a9ab451e485dbbca291bbfe26']
    assert len(matches)==1,'Saved module does not match live bytes: '+name
    base=matches[0][1]
    main=matches[0][0]
    candidate=pathlib.Path('production',module.replace('.js','.static-candidate.mjs')).read_bytes()
    assert not set(oldmap).intersection(b['name'] for b in add)
    assert active(name)==baseline and bmap(api(name,'/versions/'+baseline))==oldmap and config(api(name,'/settings'))==cfg
    meta={'main_module':main,'keep_assets':True,'bindings':[{'name':b,'type':'inherit'} for b in oldmap]+add,
          'compatibility_date':cfg['compatibility_date'],'compatibility_flags':cfg['compatibility_flags'] or [],
          'annotations':{'workers/message':'Normalize duplicate information URLs and enrich STORY; preserve all existing bindings and assets'}}
    boundary='----yasoya-static-'+uuid.uuid4().hex;body=bytearray()
    def append(n,d,t,filename=None):
        h='Content-Disposition: form-data; name="'+n+'"'+('; filename="'+filename+'"' if filename else '')
        body.extend(('--'+boundary+'\r\n'+h+'\r\nContent-Type: '+t+'\r\n\r\n').encode());body.extend(d);body.extend(b'\r\n')
    append('metadata',json.dumps(meta).encode(),'application/json')
    for n,d,t,f in parts:
        assert n!='metadata','Unexpected metadata part'
        append(n,candidate if n==main else d,t,f)
    body.extend(('--'+boundary+'--\r\n').encode())
    vid=api(name,'/versions?bindings_inherit=strict',bytes(body),'multipart/form-data; boundary='+boundary)['id']
    receipt['workers'][name]={'baseline':baseline,'candidate':vid,'baseline_sha256':sha(base),'candidate_sha256':sha(candidate),'state':'staged'}
    save()
    new=api(name,'/versions/'+vid);newmap=bmap(new)
    assert set(newmap)==set(oldmap)|{b['name'] for b in add},'Binding count/name drift'
    assert all(newmap[k]==v for k,v in oldmap.items()),'Existing binding drift'
    for b in add:
        assert all(newmap[b['name']].get(k)==v for k,v in b.items()),'New binding mismatch'
    assert runtime(new)==runtime(old),'Runtime drift'
    oh=set(old['resources'].get('script',{}).get('handlers',[]))
    nh=set(new['resources'].get('script',{}).get('handlers',[]))
    assert nh==oh or (name=='yasoya-honten-payments' and nh==oh|{'scheduled'}),'Handler drift'
    assert config(api(name,'/settings'))==cfg and active(name)==baseline,'Settings or active version drift'
    receipt['workers'][name].update(state='verified-inactive',bindings=len(newmap));save()
    print('VERIFIED INACTIVE',name,vid,'bindings',len(newmap),flush=True)
    return vid,cfg,oldmap,newmap

# Public Worker only. No admin change, no database or snapshot write.
name='yasoya-honten-payments'
baseline='f0b51d37-ac83-4cc9-8e1e-9406c07465cc'
admin_baseline='1e552f3d-59a0-40d5-9dd5-5f77eae91acb'
assert active(name)==baseline and active('yasoya-honten-admin')==admin_baseline
mainpages=['/','/products','/products/lemonbalm10.html','/products/yomogi10.html']
infos=['/project.html','/contact.html','/tokushoho.html','/privacy-policy.html']
before={p:public(p) for p in mainpages+infos+['/robots.txt','/sitemap.xml','/checkout.html','/products/goldenrod.html','/js/cart.js','/js/store-config.js','/js/managed-product.js','/css/home-bundle.css']}
for p in mainpages:indexable(p,before[p])
for p in infos:assert before[p]['status']==200
assert public('/api/catalog')['status']==200
assert public('/admin/',host=admin_origin)['status'] in [301,302,303,307,308,401,403]
vid=None
save()
try:
    vid,cfg,oldmap,newmap=prepare(name,baseline,'storefront-worker.js',46,[])
    assert active('yasoya-honten-admin')==admin_baseline and active(name)==baseline
    activate(name,vid)
    for attempt in range(6):
        try:
            for p in mainpages+['/checkout.html','/products/goldenrod.html','/js/cart.js','/js/store-config.js','/js/managed-product.js','/css/home-bundle.css']:
                same(p,before[p],public(p))
            robots=public('/robots.txt')
            assert robots['status']==200 and 'text/plain' in robots['headers'].get('content-type','')
            expected=before['/robots.txt']['body'].decode().replace('Allow: /api/inventory$\n','').replace('Disallow: /api/\n','Disallow: /api/\nAllow: /api/inventory$\n')
            assert robots['body'].decode()==expected
            assert 'Disallow: /admin/' in expected and 'Allow: /api/media/' in expected
            assert 'Allow: /api/quote' not in expected
            # Existing public JSON-LD must remain valid. New description is written on the next authenticated site refresh.
            import re
            for p in mainpages[2:]:
                product=public(p)
                assert b'id="yasoya-reading-visibility"' not in product['body']
                indexable(p,product)
                nodes=[json.loads(m.group(1)) for m in re.finditer(r'''<script\b[^>]*type=["']application/ld\+json["'][^>]*>(.*?)</script\s*>''',product['body'].decode(),re.I|re.S)]
                item=next(n for n in nodes if n.get('@type')=='Product')
                assert item['url']==origin+p and item['image'] and item['description']
                assert item['offers'] and all(v['priceCurrency']=='JPY' and v['price']>0 for v in item['offers'])
            home=public('/')
            indexable('/',home)
            assert home['body'].count(b'id="yasoya-reading-visibility"')==1
            assert b'.v23-reveal,.v41-reveal{opacity:1!important' in home['body']
            old_copy='愛知県で育ったレモンバームやヨモギを収穫し、自然乾燥させてお届けします。土を耕さず、肥料を施さない自然農を大切に。植物ごとの香りと味わいを、日々の一杯のお茶に。'
            new_copy='愛知県西尾市で育ったレモンバームやヨモギを収穫し、自然乾燥させてお届けします。土を耕さず、肥料を施さない自然農を大切に。植物ごとの香りと味わいを、日々の一杯のお茶に。'
            assert ''.join(html(home).text)==''.join(html(before['/']).text).replace(old_copy,new_copy)
            assert new_copy in ''.join(html(home).text)
            assert public('/',ua='Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)')['body']==home['body']
            for p in infos:
                r=public(p);indexable(p,r)
                assert html(r).canonical==[origin+p]
                if p=='/project.html':
                    assert r['body'].count(b'id="yasoya-reading-visibility"')==1
                    assert b'.v23-reveal,.v41-reveal{opacity:1!important' in r['body']
                    assert '愛知県西尾市の古民家での暮らし' in ''.join(html(r).text)
                    assert '土を耕さず' in ''.join(html(r).text)
                    assert '収穫した葉は自然乾燥させ、選別してお届けしています。' in ''.join(html(r).text)
                    assert '収穫した葉は時間をかけて' not in ''.join(html(r).text)
                else:assert html(r).text==html(before[p]).text
                for alias in [p[:-5],p[:-5]+'/',p+'/']:
                    for method in ['GET','HEAD']:
                        redirect=public(alias,method=method)
                        assert redirect['status']==301 and redirect['headers'].get('location')==origin+p,(alias,redirect['status'])
                bot=public(p,ua='Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)')
                indexable(p,bot);assert bot['body']==r['body']
            sitemap=public('/sitemap.xml');assert sitemap['status']==200
            locs=[e.text for e in ET.fromstring(sitemap['body']).iter() if e.tag.split('}')[-1]=='loc']
            assert set(locs)==set(origin+p for p in mainpages+['/project.html'])
            assert public('/api/catalog')['status']==200
            assert public('/admin/',host=admin_origin)['status'] in [301,302,303,307,308,401,403]
            assert public('/api/admin/storefront/static-publication',method='POST')['status'] in [403,404]
            assert active('yasoya-honten-admin')==admin_baseline
            assert active(name)==vid and bmap(api(name,'/versions/'+vid))==oldmap and config(api(name,'/settings'))==cfg
            break
        except Exception:
            if attempt==5:raise
            time.sleep(4)
    receipt['workers'][name]['state']='active'
    receipt['state']='public-seo-release-verified'
    receipt['story_in_current_snapshot_sitemap']=origin+'/project.html' in locs
    receipt['checks']=['All 46 original public bindings and ASSETS retained','Admin Worker unchanged','Editorial visibility CSS verified; inventory rule and product pages and checkout preserved','Four information pages canonicalized and aliases redirect','STORY content verified','Existing R2 snapshot retained; updated product descriptions require authenticated refresh']
    save()
    print('SEO RELEASE VERIFIED',json.dumps(receipt,ensure_ascii=False),flush=True)
except Exception as e:
    receipt['failure_type']=type(e).__name__;receipt['failure']=str(e)[:350]
    if vid:
        try:
            if active(name)==vid:activate(name,baseline)
            receipt['workers'][name]['state']='rolled-back'
        except Exception:receipt['workers'][name]['state']='rollback-needs-inspection'
    receipt['state']='failed';save();raise
