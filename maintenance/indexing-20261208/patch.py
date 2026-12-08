"""Patch only a fresh backup of the active bundle, preserving every other byte."""
import pathlib,json,hashlib,sys,subprocess
live=pathlib.Path(sys.argv[1]);out=pathlib.Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
manifest=json.loads((live/'manifest.json').read_text());js=[p for p in manifest['parts'] if 'javascript' in p['type'] and not p['name'].endswith('.map')];assert len(js)==1
part=js[0];original=(live/'modules'/part['name']).read_bytes();assert hashlib.sha256(original).hexdigest()==part['sha256'];source=original.decode();changes=[]
def replace(old,new,label):
 global source
 assert source.count(old)==1,label;source=source.replace(old,new);changes.append({'label':label,'old':old,'new':new})
replace('  return sellableVariants(product).length > 0;', '  return ["published", "stopped"].includes(product.status) && /^[a-z0-9-]+$/.test(product.slug) && !isRetiredTea(product);','index publication independently of checkout mappings, active variants and sales pause')
start=source.index('async function shopCanonical(env, origin) {');end=source.index('__name(shopCanonical, "shopCanonical");',start)
replace(source[start:end], 'async function shopCanonical(env, origin) {\n  return new URL("/products", origin).href;\n}\n','stable collection canonical independent of asset redirects')
replace('  const variants = sellableVariants(product);\n  const name = verifiedLabel(product)', '  const variants = product.variants.filter((v) => Number.isSafeInteger(v.price) && v.price > 0);\n  const name = verifiedLabel(product)','stable product name and amount while purchase is unavailable')
replace('  const offers = checkoutEnabled ? variants.map((v) => ({','  const offers = checkoutEnabled ? sellableVariants(product).map((v) => ({','preserve purchase eligibility for offers')
marker='// production/storefront-worker.js\n';helper=pathlib.Path('maintenance/indexing-20261208/seo-routing.js').read_text()
replace(marker,helper+'\n'+marker,'add public canonical redirect and link helpers')
replace('    if (url.origin !== env.SITE_URL) return new Response("Host rejected", { status: 403 });','    const seoRedirect = await yasoyaSeoRedirect(request, env);\n    if (seoRedirect) return seoRedirect;\n    if (url.origin !== env.SITE_URL) return new Response("Host rejected", { status: 403 });','redirect public HTTP and aliases before HTTPS host guard; API/admin unchanged')
replace('    const headers = new Headers(response.headers);\n    headers.set("Cache-Control", "no-store");','    response = yasoyaCanonicalLinks(request, response);\n    const headers = new Headers(response.headers);\n    headers.set("Cache-Control", "no-store");','normalize public internal anchor destinations only')
# Reverse exact changes and require byte-for-byte restoration of the downloaded active code.
reverse=source
for c in reversed(changes):
 assert reverse.count(c['new'])==1,c['label'];reverse=reverse.replace(c['new'],c['old'])
assert reverse.encode()==original
subprocess.run(['node','--input-type=module','--check'],input=source.encode(),check=True)
for p in manifest['parts']:
 dest=out/p['name'];dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(source.encode() if p==part else (live/'modules'/p['name']).read_bytes())
receipt={'baseline':manifest['version'],'source_sha256':part['sha256'],'candidate_sha256':hashlib.sha256(source.encode()).hexdigest(),'module':part['name'],'changes':[c['label'] for c in changes],'reverse_patch_matches_live':True}
(out/'patch-receipt.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt))
