import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import path from 'node:path';
import {createRequire} from 'node:module';
const require=createRequire(path.join(process.env.SEO_DEPS,'package.json'));
const {Miniflare}=require('miniflare');
const base=process.env.SEO_WORK,manifest=JSON.parse(await readFile(path.join(base,'backup/manifest.json'))),part=manifest.parts.find(p=>p.type.includes('javascript'));
const original=await readFile(path.join(base,'backup/modules',part.name),'utf8'),updated=await readFile(path.join(base,'candidate',part.name),'utf8');
const captured=JSON.parse(await readFile(path.join(base,'before.json')));
const products=JSON.parse(captured['/api/catalog'].body).products;
assert.equal(products.length,2);
const origin='https://yasoyahonten.awaiaune.com';
function asset(req){
 let p=new URL(req.url).pathname;
 if(p==='/products.html' && req.method==='HEAD')return Response.redirect(origin+'/products',301);
 if(p==='/products/lemonbalm.html')p='/products/lemonbalm10.html';
 if(p==='/index.html')p='/';if(p==='/products.html'||p==='/products/')p='/products';
 const c=captured[p];return new Response(req.method==='HEAD'?null:(c?.body||'missing'),{status:c?.status||404,headers:c?.headers||{'content-type':'text/plain'}});
}
async function fixture(t,{source=updated,data=products,checkout='1'}={}){
 const visible=data.filter(p=>['published','stopped'].includes(p.status));
 const injected=`\nproductionIdentity=()=>{};productionDatabase=async()=>{};Store.prototype.publicProducts=async()=>${JSON.stringify(visible)};Store.prototype.products=async()=>[];Store.prototype.retiredProductIds=async()=>new Set();Store.prototype.one=async()=>({id:'test',detail_json:JSON.stringify({productIds:${JSON.stringify(visible.map(p=>p.id))}})});`;
 const mf=new Miniflare({modules:true,script:source+injected,compatibilityDate:'2026-08-04',bindings:{RUNTIME_TIER:'production',SITE_URL:origin,PRODUCTION_STOREFRONT_ENABLED:'1',PRODUCTION_CHECKOUT_ENABLED:checkout,PRODUCTION_MANAGED_CHECKOUT_ENABLED:checkout,STOREFRONT_FEATURED_ENABLED:'1',STOREFRONT_RETIRE_GOLDENROD:'1'},serviceBindings:{ASSETS:asset},outboundService:()=>{throw Error('No external effects allowed in test');}});t.after(()=>mf.dispose());return mf;
}
const get=(mf,p,options={})=>mf.dispatchFetch((p.startsWith('http')?'':origin)+p,{redirect:'manual',...options});
const canonical=s=>s.match(/<link rel="canonical" href="([^"]+)"/g)||[];
test('canonical pages keep body/design/purchase content; only old internal anchor URLs change',async t=>{
 const [old,mf]=await Promise.all([fixture(t,{source:original}),fixture(t)]);
 for(const p of ['/','/products','/products/lemonbalm10.html','/products/yomogi10.html']){
  const a=await get(old,p),b=await get(mf,p);assert.equal(a.status,200);assert.equal(b.status,200);const x=await a.text(),y=await b.text();
  assert.deepEqual(canonical(y),canonical(x));assert(!y.includes('noindex'));assert.equal(b.headers.get('x-robots-tag'),null);
  // Normalize exactly the allowed anchor href edits, then compare all remaining HTML bytes.
  const normalize=s=>s.replaceAll('href="/index.html"','href="/"').replaceAll('href="index.html"','href="/"').replaceAll('href="../index.html"','href="/"').replaceAll('href="/products.html"','href="/products"').replaceAll('href="products.html"','href="/products"').replaceAll('href="../products.html"','href="/products"');
  assert.equal(y,normalize(x),p);
 }
 for(const p of ['/checkout.html','/js/cart.js','/js/admin-management.js','/js/managed-product.js','/css/editorial-v41-home.css']){
  const a=await get(old,p),b=await get(mf,p);assert.equal(a.status,b.status,p);assert.equal(await a.text(),await b.text(),p);
 }
});
test('legacy aliases and HTTP use one permanent redirect, preserve query, and avoid internal template loops',async t=>{
 const mf=await fixture(t);
 for(const [p,target] of [['/index.html','/'],['/products.html','/products'],['/products/','/products'],['/products/lemonbalm.html','/products/lemonbalm10.html'],['/products/yomogi.html','/products/yomogi10.html'],['/products/lemonbalm','/products/lemonbalm10.html']]){
  for(const method of ['GET','HEAD']) {const r=await get(mf,p+'?ref=test',{method});assert.equal(r.status,301);assert.equal(r.headers.get('location'),origin+target+'?ref=test');if(method==='HEAD')assert.equal(await r.text(),'');}
 }
 const http=await get(mf,'http://yasoyahonten.awaiaune.com/products.html');assert.equal(http.status,301);assert.equal(http.headers.get('location'),origin+'/products');
 assert.equal((await get(mf,'/products/lemonbalm10.html')).status,200);
 const absent=await fixture(t,{data:[]});assert.equal((await get(absent,'/products/lemonbalm.html')).status,404);
 assert.equal((await get(mf,'https://untrusted.invalid/index.html')).status,403);
});
test('published and stopped pages stay indexable without mappings, active variants, stock or global checkout',async t=>{
 for(const status of ['published','stopped']){
  const data=structuredClone(products);for(const p of data){p.status=status;p.checkoutVariantIds=[];p.variants.forEach(v=>{v.active=false;v.availableQuantity=0;});}
  const mf=await fixture(t,{data,checkout:'0'});
  for(const p of data){const r=await get(mf,'/products/'+p.slug+'.html');assert.equal(r.status,200);assert.equal(r.headers.get('x-robots-tag'),null);const s=await r.text();assert.equal(canonical(s).length,1);assert(s.includes('10g'));assert(s.includes('disabled data-site-disabled="true"'));assert(!s.includes('"@type":"Offer"'));}
  const sitemap=await(await get(mf,'/sitemap.xml')).text();for(const p of data)assert(sitemap.includes('/products/'+p.slug+'.html'));
 }
});
test('draft/archived and retired products remain unavailable; sitemap and robots match canonical set',async t=>{
 const mf=await fixture(t);assert.equal((await get(mf,'/products/goldenrod.html')).status,410);assert.equal((await get(mf,'/products/not-found.html')).status,404);
 for(const status of ['draft','archived']){const data=structuredClone(products);data[0].status=status;const f=await fixture(t,{data});assert.equal((await get(f,'/products/'+data[0].slug+'.html')).status,404);assert(!(await(await get(f,'/sitemap.xml')).text()).includes(data[0].slug));}
 const sitemap=await(await get(mf,'/sitemap.xml')).text();assert.equal((sitemap.match(/<loc>/g)||[]).length,4);assert(!sitemap.includes('/products.html'));assert(sitemap.includes(origin+'/products</loc>'));
 const robots=await(await get(mf,'/robots.txt')).text();assert(robots.includes('Allow: /api/media/'));assert(robots.includes('Sitemap: '+origin+'/sitemap.xml'));
 const checkout=await get(mf,'/checkout.html');assert.equal(checkout.headers.get('x-robots-tag'),'noindex');
});
