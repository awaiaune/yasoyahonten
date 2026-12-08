import os,json,pathlib,urllib.request,urllib.error,hashlib,uuid,sys,xml.etree.ElementTree as ET
from html.parser import HTMLParser
work=pathlib.Path(os.environ['SEO_WORK']);origin='https://yasoyahonten.awaiaune.com';name='yasoya-honten-payments';root='https://api.cloudflare.com/client/v4/accounts/'+os.environ['CF_ACCOUNT_ID']+'/workers/scripts/'+name;auth={'Authorization':'Bearer '+os.environ['CF_API_TOKEN']}
active_paths=['/','/products','/products/lemonbalm10.html','/products/yomogi10.html']
protected=['/checkout','/contact','/privacy-policy','/checkout.html','/js/cart.js','/js/admin-management.js','/js/managed-product.js','/css/editorial-v41-home.css','/js/store-config.js','/api/catalog','/contact.html','/privacy-policy.html','/tokushoho.html','/project']
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a,**kw):return None
opener=urllib.request.build_opener(NoRedirect)
def save(p,v): (work/p).write_text(json.dumps(v,ensure_ascii=False,indent=2))
def api(path,data=None,ctype='application/json'):
 body=json.dumps(data).encode() if isinstance(data,dict) else data
 req=urllib.request.Request(root+path,headers={**auth,'Content-Type':ctype},data=body,method='POST' if data is not None else 'GET')
 try:
  with urllib.request.urlopen(req,timeout=70) as r:j=json.load(r)
 except urllib.error.HTTPError as e:raise RuntimeError('Cloudflare request failed HTTP '+str(e.code)) from None
 assert j['success'];return j['result']
def active():
 v=api('/deployments')['deployments'][0]['versions'];assert len(v)==1 and v[0]['percentage']==100;return v[0]['version_id']
def bindings(v):
 b=v['resources']['bindings'];return b.get('bindings',b.get('items',[])) if isinstance(b,dict) else b
def fp(v):return hashlib.sha256(json.dumps(v,sort_keys=True).encode()).hexdigest()
def bfp(v):return fp(sorted(bindings(v),key=lambda b:b['name']))
def settings(s):return {k:s.get(k) for k in ['logpush','tail_consumers','observability','tags','usage_model','placement','limits','compatibility_date','compatibility_flags','assets']}
def public(p,ua='Mozilla/5.0 YASOYA-SEO-Verification/20261208',method='GET'):
 req=urllib.request.Request((origin+p) if not p.startswith('http') else p,method=method,headers={'User-Agent':ua,'Cache-Control':'no-cache'})
 try:r=opener.open(req,timeout=45)
 except urllib.error.HTTPError as e:r=e
 with r:return {'status':r.status,'headers':{k.lower():v for k,v in r.headers.items()},'body':r.read().decode('utf-8')}
def capture():return {p:public(p) for p in active_paths+protected+['/sitemap.xml','/robots.txt']}
if sys.argv[1]=='capture':
 before=capture();save('before.json',before);assert all(before[p]['status']==200 for p in active_paths+['/api/catalog','/sitemap.xml','/robots.txt']);assert all(v['status'] in [200,301,302,307,308] for v in before.values()),{p:v['status'] for p,v in before.items()};print('Captured live HTML, checkout, catalog and protected assets for verification');raise SystemExit()
manifest=json.loads((work/'backup/manifest.json').read_text());old=json.loads((work/'backup/version.json').read_text());config=json.loads((work/'backup/settings.json').read_text());proof=json.loads((work/'candidate/patch-receipt.json').read_text());baseline=manifest['version'];receipt={'baseline':baseline,'state':'preflight','checks':[]};save('deployment.json',receipt)
assert proof['baseline']==baseline and proof['reverse_patch_matches_live'];assert active()==baseline,'Concurrent production change'
assert bfp(api('/versions/'+baseline))==bfp(old);assert settings(api('/settings'))==settings(config)
listing=api('/versions?per_page=1');items=listing.get('items',listing.get('versions',[])) if isinstance(listing,dict) else listing;assert items[0]['id']==baseline,'Latest upload differs from active baseline'
meta={'main_module':proof['module'],'keep_assets':True,'bindings':[{'name':b['name'],'type':'inherit'} for b in bindings(old)],'compatibility_date':config['compatibility_date'],'compatibility_flags':config.get('compatibility_flags',[]),'annotations':{'workers/message':'SEO 20261208: exact active bundle patch; canonical URLs and index eligibility; no commerce/data changes'}}
boundary='----yasoya-seo-'+uuid.uuid4().hex;body=bytearray()
def append(n,d,t,filename=None):
 h='Content-Disposition: form-data; name="'+n+'"'+('; filename="'+filename+'"' if filename else '')
 body.extend(('--'+boundary+'\r\n'+h+'\r\nContent-Type: '+t+'\r\n\r\n').encode());body.extend(d);body.extend(b'\r\n')
append('metadata',json.dumps(meta).encode(),'application/json')
for p in manifest['parts']:
 d=(work/'candidate'/p['name']).read_bytes()
 assert hashlib.sha256(d).hexdigest()==(proof['candidate_sha256'] if p['name']==proof['module'] else p['sha256'])
 append(p['name'],d,p['type'],p['filename'])
body.extend(('--'+boundary+'--\r\n').encode());vid=api('/versions?bindings_inherit=strict',bytes(body),'multipart/form-data; boundary='+boundary)['id'];receipt['candidate']=vid;save('deployment.json',receipt)
new=api('/versions/'+vid);assert bfp(new)==bfp(old),'Bindings changed'
for key in ['script','script_runtime']:
 a=old['resources'].get(key,{});b=new['resources'].get(key,{})
 for field in ['handlers','named_handlers','compatibility_date','compatibility_flags','exports','migration_tag']:
  assert a.get(field)==b.get(field),'Runtime changed '+key+'.'+field
assert settings(api('/settings'))==settings(config);assert active()==baseline
receipt['state']='verified-inactive';save('deployment.json',receipt);print('Verified inactive version',vid,'with all',len(bindings(old)),'bindings and assets retained',flush=True)
def activate(target):
 try:api('/deployments',{'strategy':'percentage','versions':[{'version_id':target,'percentage':100}]})
 except Exception:
  if active()!=target:raise
 assert active()==target
class HTML(HTMLParser):
 def __init__(self):super().__init__();self.canonical=[];self.links=[];self.noindex=False;self.text=[];self.skip=0
 def handle_starttag(self,t,attrs):
  a=dict(attrs)
  if t in ['script','style','template']:self.skip+=1
  if t=='link' and a.get('rel')=='canonical':self.canonical.append(a.get('href'))
  if t=='a' and a.get('href'):self.links.append(a['href'])
  if t=='meta' and a.get('name','').lower() in ['robots','googlebot'] and 'noindex' in a.get('content','').lower():self.noindex=True
 def handle_endtag(self,t):
  if t in ['script','style','template']:self.skip=max(0,self.skip-1)
 def handle_data(self,s):
  if not self.skip and s.strip():self.text.append(s.strip())
def smoke():
 before=json.loads((work/'before.json').read_text());after=capture();save('after.json',after)
 for p in protected:
  # Anchors in informational HTML are normalized; compare their full text separately.
  assert after[p]['status']==before[p]['status'] and after[p]['headers'].get('location')==before[p]['headers'].get('location'),p
  if 'text/html' not in before[p]['headers'].get('content-type','') or p=='/checkout.html':assert after[p]['body']==before[p]['body'],p
  else:
   a=HTML();a.feed(before[p]['body']);b=HTML();b.feed(after[p]['body']);assert a.text==b.text,p
 for ua in ['Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 Chrome/131.0.0.0 Mobile Safari/537.36','Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)']:
  for p in active_paths:
   r=public(p,ua);h=HTML();h.feed(r['body']);assert r['status']==200 and h.canonical==[origin+p] and not h.noindex and 'noindex' not in r['headers'].get('x-robots-tag','').lower() and not r['headers'].get('cf-mitigated'),p
   oldh=HTML();oldh.feed(before[p]['body']);assert oldh.text==h.text,'Visible content changed '+p
   assert not any(x in h.links for x in ['/index.html','/products.html','../index.html','../products.html','index.html','products.html']),p
   assert len(' '.join(h.text))>200,p
  for p,target in [('/index.html','/'),('/products.html','/products'),('/products/','/products'),('/products/lemonbalm.html','/products/lemonbalm10.html'),('/products/yomogi.html','/products/yomogi10.html')]:
   for method in ['GET','HEAD']:
    r=public(p,ua,method);assert r['status']==301 and r['headers'].get('location')==origin+target,(p,r['status'])
  assert public('/products/goldenrod.html',ua)['status']==410
  assert public('/products/does-not-exist.html',ua)['status']==404
  r=public('http://yasoyahonten.awaiaune.com/',ua);assert r['status']==301 and r['headers'].get('location')==origin+'/'
 urls=[e.text for e in ET.fromstring(after['/sitemap.xml']['body']).iter('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')];assert set(urls)=={origin+p for p in active_paths};assert after['/robots.txt']['body']==before['/robots.txt']['body']
 assert active()==vid and bfp(api('/versions/'+vid))==bfp(old) and settings(api('/settings'))==settings(config)
 receipt['checks']=['4 canonical pages HTTP 200, HTML body, self canonical, no noindex; browser and Googlebot UA','legacy URL 301 GET/HEAD, goldenrod 410, missing product 404, HTTP to HTTPS 301','canonical internal anchors and sitemap match','visible text, product descriptions, checkout, cart, catalog, JS/CSS, CSP and runtime/bindings preserved']
 for p in active_paths+protected:assert after[p]['headers'].get('content-security-policy')==before[p]['headers'].get('content-security-policy'),p
try:
 receipt['state']='activating';save('deployment.json',receipt);activate(vid);receipt['state']='active-pending-verification';save('deployment.json',receipt);smoke();receipt['state']='production-verified';save('deployment.json',receipt);print('PRODUCTION VERIFIED',json.dumps(receipt),flush=True)
except Exception as e:
 receipt['failure']=str(e);save('deployment.json',receipt)
 if active()==vid:activate(baseline);receipt['state']='rolled-back';save('deployment.json',receipt);print('Rolled back our candidate to exact baseline',flush=True)
 raise
