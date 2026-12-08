import os,json,pathlib,urllib.request,urllib.error,hashlib,email.parser,email.policy,re
out=pathlib.Path(os.environ['SEO_WORK'])/'backup';out.mkdir(parents=True,exist_ok=True)
root='https://api.cloudflare.com/client/v4';account=os.environ['CF_ACCOUNT_ID'];name='yasoya-honten-payments';base=f'/accounts/{account}/workers/scripts/{name}';auth={'Authorization':'Bearer '+os.environ['CF_API_TOKEN']}
def get(path,raw=False):
 with urllib.request.urlopen(urllib.request.Request(root+path,headers=auth),timeout=45) as r:
  if raw:return r.headers['content-type'],r.read()
  j=json.load(r)
 assert j['success'];return j['result']
def save(n,v): (out/n).write_text(json.dumps(v,ensure_ascii=False,indent=2))
deps=get(base+'/deployments');v=deps['deployments'][0]['versions'];assert len(v)==1 and v[0]['percentage']==100;vid=v[0]['version_id']
version=get(base+'/versions/'+vid);settings=get(base+'/settings');ctype,body=get(base+'/content/v2',True)
msg=email.parser.BytesParser(policy=email.policy.default).parsebytes(('Content-Type: '+ctype+'\r\nMIME-Version: 1.0\r\n\r\n').encode()+body);assert msg.is_multipart()
(out/'content.multipart').write_bytes(body);(out/'content-type.txt').write_text(ctype)
parts=[]
for p in msg.iter_parts():
 n=p.get_param('name',header='content-disposition');d=p.get_payload(decode=True)
 assert n and '..' not in n and not n.startswith('/');f=out/'modules'/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(d)
 parts.append({'name':n,'type':p.get_content_type(),'filename':p.get_filename() or n,'sha256':hashlib.sha256(d).hexdigest(),'size':len(d)})
save('deployments.json',deps);save('version.json',version);save('settings.json',settings);save('manifest.json',{'worker':name,'version':vid,'parts':parts})
assert get(base+'/deployments')['deployments'][0]['versions']==v,'Live changed during snapshot'
print('BACKUP:',vid,'PARTS:',json.dumps(parts),flush=True)
waf={}
try:
 zones=get('/zones?name=awaiaune.com');assert len(zones)==1;z=zones[0]['id']
 for label,path in {'bot_management':'/bot_management','security_level':'/settings/security_level','browser_check':'/settings/browser_check','waf_custom':'/rulesets/phases/http_request_firewall_custom/entrypoint','waf_managed':'/rulesets/phases/http_request_firewall_managed/entrypoint','rate_limits':'/rulesets/phases/http_ratelimit/entrypoint','firewall_rules':'/firewall/rules','ip_access':'/firewall/access_rules/rules'}.items():
  try:waf[label]=get('/zones/'+z+path)
  except urllib.error.HTTPError as e:waf[label]={'http_error':e.code}
except (urllib.error.HTTPError,AssertionError) as e:waf={'access_error':getattr(e,'code',str(e))}
save('waf.json',waf);print('WAF:',json.dumps(waf),flush=True)
print('Snapshot complete; no production changes')
