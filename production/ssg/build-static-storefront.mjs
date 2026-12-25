import { readFile, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

// This function is embedded in the candidate Worker, without Node dependencies.
function staticStorefrontRuntime(dynamic, identity, catalogVersion, authorizeAdmin) {
  const KEY = 'public-storefront/v1.json';
  const MAX_BYTES = 8 * 1024 * 1024;
  const PUBLISH_PATH = '/api/admin/storefront/static-publication';
  const legal = ['/project.html','/contact.html','/tokushoho.html','/privacy-policy.html'];
  // Existing navigation uses these .html URLs. Keep them; normalize alternatives.
  const infoAliases = new Map(legal.flatMap(p => [[p.slice(0,-5),p],[p.slice(0,-5)+'/',p],[p+'/',p]]));
  // Keep editorial text visible even when the visitor never scrolls or JS fails.
  // Preserve galleries, carousel panels and all purchase controls.
  const readingStyle = '<style id="yasoya-reading-visibility">.reveal,.v23-reveal,.v41-reveal{opacity:1!important;transform:none!important;visibility:visible!important}@media(max-width:767px) and (min-height:1000px){.hero{min-height:min(100svh,960px)!important;height:auto!important;grid-template-rows:auto auto!important}.hero-left{min-height:390px!important}.hero-right{height:min(46svh,460px)!important}}</style>';
  async function infoCanonical(request, response, origin) {
    const u = new URL(request.url);
    if (u.origin === origin && u.pathname === '/robots.txt' && request.method !== 'HEAD' && response.status === 200 && response.headers.get('content-type')?.includes('text/plain')) {
      const body = await response.text();
      const updated = body.replace(/^Allow: \/api\/inventory\$\r?\n/gm,'').replace(/^Disallow: \/api\/\r?$/m,()=> 'Disallow: /api/\nAllow: /api/inventory$');
      const h = new Headers(response.headers);
      for (const k of ['content-length','content-encoding','etag','last-modified']) h.delete(k);
      return new Response(updated,{status:response.status,headers:h});
    }
    if (u.origin !== origin || !(legal.includes(u.pathname) || u.pathname === '/') || response.status !== 200 ||
        !response.headers.get('content-type')?.includes('text/html') || request.method === 'HEAD') return response;
    let body = await response.text();
    if ((u.pathname === '/' || u.pathname === '/project.html') && !body.includes('id="yasoya-reading-visibility"')) {
      body = body.replace(/<\/head\s*>/i, m=>readingStyle+m);
    }
    if (u.pathname === '/') {
      const previous = '八草屋本店の自然乾燥ハーブティー。レモンバームやヨモギなど、植物ごとの個性を、一杯のお茶に。';
      const approvedContext = '愛知県西尾市で育ったレモンバームやヨモギを収穫し、自然乾燥させてお届けします。土を耕さず、肥料を施さない自然農を大切に。植物ごとの香りと味わいを、日々の一杯のお茶に。';
      const updated = body.replace(previous,()=>approvedContext).replace('愛知県で育ったレモンバームやヨモギを収穫し、自然乾燥させてお届けします。土を耕さず、肥料を施さない自然農を大切に。植物ごとの香りと味わいを、日々の一杯のお茶に。',()=>approvedContext);
      const headers = new Headers(response.headers);
      for (const k of ['content-length','content-encoding','etag','last-modified']) headers.delete(k);
      return new Response(updated,{status:response.status,headers});
    }
    if (u.pathname === '/project.html') {
      // Extend existing OUR ACTIVITY copy, keeping the layout and headings.
      const oldCopy = '八草屋本店では、自然の中で育った植物を収穫し、乾燥・選別して届けています。';
      const newCopy = '八草屋本店は、愛知県西尾市の古民家での暮らしから生まれました。庭では土を耕さず、肥料を施さない自然農を大切にしながら植物を育てています。収穫した葉は自然乾燥させ、選別してお届けしています。身近な植物の香りや味わいを、日々の一杯のお茶として楽しんでいただけたらと思います。';
      body = body.replace(oldCopy,()=>newCopy).replace('八草屋本店は、愛知県の古民家での暮らしから生まれました。','八草屋本店は、愛知県西尾市の古民家での暮らしから生まれました。');
      body = body.replace('収穫した葉は時間をかけて自然乾燥させ、選別してお届けしています。','収穫した葉は自然乾燥させ、選別してお届けしています。');
    }
    const canonical = '<link rel="canonical" href="'+origin+u.pathname+'">';
    const stripped = body.replace(/<link\b[^>]*\brel\s*=\s*["']canonical["'][^>]*>/gi,'');
    const updated = stripped.replace(/<\/head\s*>/i,canonical+'\n$&');
    const h = new Headers(response.headers);
    for (const k of ['content-length','content-encoding','etag','last-modified']) h.delete(k);
    return new Response(updated,{status:response.status,headers:h});
  }
  const aliases = new Map([['/index.html','/'],['/products.html','/products'],['/products/','/products'],
    ['/products/lemonbalm','/products/lemonbalm10.html'],['/products/lemonbalm.html','/products/lemonbalm10.html'],['/products/lemonbalm/','/products/lemonbalm10.html'],
    ['/products/yomogi','/products/yomogi10.html'],['/products/yomogi.html','/products/yomogi10.html'],['/products/yomogi/','/products/yomogi10.html']]);
  const allowedPath = p => p === '/' || p === '/products' || p === '/robots.txt' || p === '/sitemap.xml' ||
    /^\/products\/[a-z0-9-]+\.html$/.test(p) || /^\/(?:project|contact|tokushoho|privacy-policy)(?:\.html|\/)?$/.test(p);
  const isProduct = p => /^\/products\/[a-z0-9-]+\.html$/.test(p);
  function sitemapPaths(xml, origin) {
    const locs = [...xml.matchAll(/<loc>\s*([^<]+)\s*<\/loc>/g)].map(m => m[1].trim());
    const paths = locs.map(loc => {
      const u = new URL(loc);
      if (u.origin !== origin || u.search || u.hash ||
          !(u.pathname === '/' || u.pathname === '/products' || u.pathname === '/project.html' || isProduct(u.pathname))) throw Error('Unexpected sitemap URL: ' + loc);
      return u.pathname;
    });
    if (!paths.includes('/') || !paths.includes('/products') || new Set(paths).size !== paths.length || paths.length > 100)
      throw Error('Incomplete/oversized sitemap');
    return paths;
  }
  function publicHeaders(response) {
    const out = {};
    for (const k of ['content-type','content-security-policy','x-content-type-options','x-robots-tag','referrer-policy','permissions-policy','x-frame-options','content-language'])
      if (response.headers.has(k)) out[k] = response.headers.get(k);
    if (response.headers.has('set-cookie')) throw Error('Unexpected cookie on public page');
    return out;
  }
  function assertHtml(body, headers, canonical) {
    if (!headers['content-type']?.includes('text/html') || !/<html[\s>]/i.test(body) || !/<body[\s>]/i.test(body) || body.length < 500)
      throw Error('Incomplete HTML: ' + canonical);
    if (canonical && (/\bnoindex\b/i.test(headers['x-robots-tag'] || '') || /<meta\b[^>]*\bname\s*=\s*["'](?:robots|googlebot)["'][^>]*\bnoindex\b/i.test(body) ||
      /<meta\b[^>]*\bcontent\s*=\s*["'][^"']*\bnoindex\b[^"']*["'][^>]*\bname\s*=\s*["'](?:robots|googlebot)["']/i.test(body)))
      throw Error('Indexing disabled: ' + canonical);
    if (canonical) {
      const tags = [...body.matchAll(/<link\b[^>]*\brel\s*=\s*["']canonical["'][^>]*>/gi)];
      const values = tags.map(m => m[0].match(/\bhref\s*=\s*["']([^"']+)["']/i)?.[1]);
      if (values.length !== 1 || values[0] !== canonical) throw Error('Canonical mismatch: ' + canonical);
    }
  }
  async function build(env, ctx) {
    identity(env);
    const bucket = env.STOREFRONT_SNAPSHOTS;
    if (!bucket) throw Error('Missing STOREFRONT_SNAPSHOTS binding');
    const origin = new URL(env.SITE_URL).origin;
    const prior = await bucket.head(KEY);
    const initial = await catalogVersion(env);
    const entries = Object.create(null);
    const get = p => dynamic.fetch(new Request(origin + p, {method:'GET', headers:{accept:'text/html,application/xml,text/plain'}}), env, ctx);
    async function capture(p, canonical, depth = 0) {
      if (depth > 4 || !allowedPath(p)) throw Error('Unexpected redirect: ' + p);
      if (Object.hasOwn(entries,p)) return;
      const response = await infoCanonical(new Request(origin+p),await get(p),origin);
      const headers = publicHeaders(response);
      if ([301,302,307,308].includes(response.status)) {
        if (canonical) throw Error('Canonical URL redirected: ' + p);
        const location = new URL(response.headers.get('location') || '',origin+p);
        if (location.origin !== origin || location.search || location.hash || location.pathname === p || !allowedPath(location.pathname))
          throw Error('Unsafe redirect: ' + p);
        await capture(location.pathname, null, depth+1);
        entries[p] = {status:response.status, headers:{...headers,location:location.pathname},body:''};
        return;
      }
      if (response.status !== 200) throw Error('Public page not healthy: ' + p + ' ' + response.status);
      const body = await response.text();
      if (p === '/robots.txt') {
        if (!headers['content-type']?.includes('text/plain') || !body.includes('Sitemap: '+origin+'/sitemap.xml'))
          throw Error('Invalid robots.txt');
      } else if (p === '/sitemap.xml') {
        if (!headers['content-type']?.includes('xml')) throw Error('Invalid sitemap MIME');
      } else assertHtml(body, headers, canonical);
      entries[p] = {status:200,headers,body};
    }
    await capture('/sitemap.xml',null);
    const paths = sitemapPaths(entries['/sitemap.xml'].body,origin);
    await capture('/robots.txt',null);
    for (const p of paths) await capture(p,origin+p);
    for (const p of legal) await capture(p,origin+p);
    if (initial !== await catalogVersion(env)) throw Error('Catalog changed during generation; keep previous release');
    const finalSitemap = await get('/sitemap.xml');
    if (finalSitemap.status !== 200 || await finalSitemap.text() !== entries['/sitemap.xml'].body)
      throw Error('Sitemap changed during generation');
    const existing = await bucket.get(KEY);
    if (existing && existing.size <= MAX_BYTES) {
      const old = await existing.json();
      if (old.schema === 1 && old.origin === origin && JSON.stringify(old.entries) === JSON.stringify(entries)) return {paths:Object.keys(entries),builtAt:old.builtAt,unchanged:true};
    }
    const snapshot = {schema:1,origin,builtAt:Date.now(),entries};
    const payload = JSON.stringify(snapshot);
    if (new TextEncoder().encode(payload).length > MAX_BYTES) throw Error('Snapshot too large');
    // One atomic R2 object: no mixture of releases. Compare-and-swap prevents older concurrent writes.
    const put = await bucket.put(KEY,payload,{httpMetadata:{contentType:'application/json'},
      onlyIf:prior ? {etagMatches:prior.etag} : {etagDoesNotMatch:'*'}});
    if (!put) throw Error('Concurrent snapshot publication; retry the publish button');
    return {paths:Object.keys(entries),builtAt:snapshot.builtAt,unchanged:false};
  }
  async function serve(request, env) {
    if (env.STOREFRONT_STATIC_READ !== '1' || !env.STOREFRONT_SNAPSHOTS || env.PRODUCTION_STOREFRONT_ENABLED !== '1') return null;
    if (!['GET','HEAD'].includes(request.method)) return null;
    const url = new URL(request.url);
    if (url.origin !== new URL(env.SITE_URL).origin || url.origin !== env.SITE_URL) return null;
    const alias = aliases.get(url.pathname);
    if (!allowedPath(url.pathname) && !alias) return null;
    if ([...url.searchParams.keys()].some(k=>!/^utm_[a-z0-9_]+$/i.test(k) && !['gclid','fbclid'].includes(k))) return null;
    identity(env);
    const obj = await env.STOREFRONT_SNAPSHOTS.get(KEY);
    if (!obj || obj.size > MAX_BYTES) return null;
    const snap = await obj.json();
    if (snap.schema !== 1 || snap.origin !== url.origin || !Number.isFinite(snap.builtAt) ||
        snap.builtAt > Date.now()+60000 || !snap.entries) return null;
    let entry = Object.hasOwn(snap.entries,url.pathname) ? snap.entries[url.pathname] : null;
    if (!entry && alias && Object.hasOwn(snap.entries,alias)) entry={status:301,headers:{location:alias},body:''};
    if (!entry || ![200,301,302,307,308].includes(entry.status)) return null;
    const headers = new Headers(entry.headers);
    if (headers.has('location')) headers.set('location',new URL(headers.get('location')+url.search,url.origin).href);
    headers.set('cache-control','no-store');
    headers.set('x-yasoya-storefront','static-snapshot');
    headers.set('x-yasoya-snapshot-at',new Date(snap.builtAt).toISOString());
    return new Response(request.method === 'HEAD' ? null : entry.body,{status:entry.status,headers});
  }
  return {
    async fetch(request,env,ctx) {
      const url = new URL(request.url);
      if (url.pathname === PUBLISH_PATH) {
        const json = (body,status=200) => new Response(JSON.stringify(body),{status,headers:{'content-type':'application/json; charset=utf-8','cache-control':'no-store','x-robots-tag':'noindex'}});
        if (url.origin !== env.PRODUCTION_ADMIN_ORIGIN) return json({error:{message:'Not found'}},404);
        if (request.method !== 'POST') return json({error:{message:'Method not allowed'}},405);
        try { identity(env); await authorizeAdmin(request,env); } catch { return json({error:{message:'管理者認証が必要です。'}},403); }
        if (env.STOREFRONT_STATIC_BUILD !== '1') return json({error:{message:'サイト更新機能が無効です。'}},503);
        try { return json({ok:true,...await build(env,ctx)}); }
        catch(error) { console.warn('Static publication failed',String(error)); return json({error:{message:'サイト更新に失敗しました。前回の公開版を保持しています。もう一度サイト更新を実行してください。'}},503); }
      }
      const siteOrigin = new URL(env.SITE_URL).origin;
      if (url.origin === siteOrigin && ['GET','HEAD'].includes(request.method) && infoAliases.has(url.pathname)) {
        identity(env);
        return new Response(null,{status:301,headers:{location:new URL(infoAliases.get(url.pathname)+url.search,siteOrigin).href,'cache-control':'no-store'}});
      }
      try {
        const response = await serve(request,env);
        if (response) return await infoCanonical(request,response,siteOrigin);
      } catch(error) { console.warn('Static storefront read failed',String(error)); }
      return infoCanonical(request,await dynamic.fetch(request,env,ctx),siteOrigin);
    },
    async scheduled(event,env,ctx) {
      if (dynamic.scheduled) await dynamic.scheduled(event,env,ctx);
    }
  };
}

const expectedHash = '7e7ff60fef0a3ea75897775facf6639e65b2a26429b377fe84e6795eafab813b';
const sourceUrl = new URL('../storefront-worker.js', import.meta.url);
const outUrl = new URL('../storefront-worker.static-candidate.mjs', import.meta.url);
async function compile() {
  let source = await readFile(sourceUrl,'utf8');
  if (createHash('sha256').update(source).digest('hex') !== expectedHash) throw Error('Saved production module changed; inspect before rebase');
  const anchor = 'export {\n  PurchaseCoordinator,\n  storefront_worker_default as default\n};';
  if (source.split(anchor).length !== 2) throw Error('Unexpected export structure');
  // Preserve the exact current dynamic handler, all bindings, assets and the DO export.
  const wrapper = '\n'+staticStorefrontRuntime.toString()+
    '\nconst staticStorefront = staticStorefrontRuntime(storefront_worker_default, productionIdentity, async env => {'+
    ' await productionDatabase(env); const store = new Store(env); return JSON.stringify([await store.publicProducts(), await featuredProducts(store)]); }, async (request,env) => { await assertProductionAdmin(request,env); productionGrant(env,"draft"); });\n'+
    'export { PurchaseCoordinator, staticStorefront as default };\n';
  // Only ordinary public file assets skip the DB identity query; APIs, checkout and HTML retain their original gates.
  const assetsAnchor = '      await productionDatabase(env);\n      response = await seoResource(request, env) || await renderV53(request, env);';
  if (source.split(assetsAnchor).length !== 2) throw Error('Unexpected public asset gate');
  const assetGate = '      const publicFile = /^\\/(?:css|images|fonts|js)\\/[a-zA-Z0-9_./-]+\\.(?:css|js|mjs|png|jpe?g|webp|avif|gif|svg|ico|woff2?|ttf)$/i.test(url.pathname) && !/^\\/js\\/admin/i.test(url.pathname) || /^\\/favicon\\.(?:png|ico|svg)$/i.test(url.pathname);\n      if (!publicFile) await productionDatabase(env);\n      response = await seoResource(request, env) || await renderV53(request, env);';
  source = source.replace(assetsAnchor,assetGate);
  const sitemapAnchor = 'const urls = [origin + "/", shop];';
  if (source.split(sitemapAnchor).length !== 2) throw Error('Unexpected sitemap baseline');
  source = source.replace(sitemapAnchor,'const urls = [origin + "/", shop, origin + "/project.html"];');
  // Use the published product's own introduction, never a fabricated availability value.
  const descriptionMatches = [...source.matchAll(/^  const description = BRAND \+ .*;$/gm)];
  if (descriptionMatches.length !== 1) throw Error('Unexpected product description baseline');
  const descriptionLine = descriptionMatches[0][0];
  source = source.replace(descriptionLine,()=>descriptionLine.replace('const description =','const fallbackDescription =')+'\n  const description = (typeof product.description === "string" ? product.description.trim().split(/\\n\\s*\\n/)[0].replace(/\\s+/g," ").trim() : "") || fallbackDescription;');
  source = source.replace(anchor,()=>wrapper).replace(/^\/\/# sourceMappingURL=.*$/m,'');
  await writeFile(outUrl,source);
  const check = spawnSync(process.execPath,['--check',fileURLToPath(outUrl)],{stdio:'inherit'});
  if (check.status !== 0) throw Error('Worker syntax check failed');
  console.log('Candidate built:',fileURLToPath(outUrl));
  const adminUrl = new URL('../admin-worker.js',import.meta.url);
  const adminOut = new URL('../admin-worker.static-candidate.mjs',import.meta.url);
  let admin = await readFile(adminUrl,'utf8');
  const uiLine = admin.split('\n').find(line=>line.startsWith('const YASOYA_UI_20261123='));
  if (!uiLine) throw Error('Admin UI baseline missing');
  const ui = JSON.parse(uiLine.slice('const YASOYA_UI_20261123='.length).replace(/;$/,''));
  let body = ui['/js/admin-management.js'].body;
  const uiAnchor = "  $('reloadHome').onclick = () => work(home);";
  if (body.split(uiAnchor).length !== 2) throw Error('Unexpected admin UI baseline');
  body = body.replace(uiAnchor,uiAnchor+
    '\n  const siteUpdate=document.createElement("button");siteUpdate.type="button";siteUpdate.id="publishStaticSite";siteUpdate.className="secondary";siteUpdate.textContent="サイトを更新";'+
    '\n  const siteStatus=document.createElement("p");siteStatus.id="staticSiteMessage";siteStatus.className="message";siteStatus.setAttribute("role","status");siteStatus.textContent="公開済みの商品情報で全ページを更新します。下書きは公開しません。";'+
    '\n  $("reloadHome").after(siteUpdate,siteStatus);'+
    '\n  siteUpdate.onclick=()=>work(async()=>{const r=await write("/api/admin/storefront/static-publication",{});if(!r.ok)throw Error("サイト更新を確認できません。");const t=r.unchanged?"変更なし：現在の公開版を維持しました。":"サイト全体を更新しました（"+r.paths.length+"ページ）。";message("staticSiteMessage",t);notify(t);},"staticSiteMessage");');
  // Keep the home screen minimal. Remove only the exact unwanted heading; keep keyboard navigation functional.
  const focusAnchor = "$(panel).querySelector('h1').focus({preventScroll:true});";
  if(body.split(focusAnchor).length!==2)throw Error('Unexpected panel focus baseline');
  body=body.replace(focusAnchor,"($(panel).querySelector('h1')||$(panel).querySelector('button'))?.focus({preventScroll:true});");
  const homeAnchor = "  $('reloadHome').onclick = () => work(home);";
  body=body.replace(homeAnchor,homeAnchor+'\n  for(const heading of $("homePanel").querySelectorAll("h1,h2,h3"))if(heading.textContent.trim()==="今日のお店")heading.remove();');
  body=body.replace('siteStatus.textContent="公開済みの商品情報で全ページを更新します。下書きは公開しません。";','');
  ui['/js/admin-management.js'].body=body;
  admin=admin.replace(uiLine,()=> 'const YASOYA_UI_20261123='+JSON.stringify(ui)+';').replace(/^\/\/# sourceMappingURL=.*$/m,'');
  await writeFile(adminOut,admin);
  const adminCheck=spawnSync(process.execPath,['--check',fileURLToPath(adminOut)],{stdio:'inherit'});
  if(adminCheck.status!==0)throw Error('Admin candidate syntax check failed');
  const uiCheck=spawnSync(process.execPath,['--check','-'],{input:body,encoding:'utf8'});
  if(uiCheck.status!==0)throw Error('Admin UI syntax check failed: '+uiCheck.stderr);
  console.log('Admin candidate built:',fileURLToPath(adminOut));

}

async function test() {
  const origin='https://example.test';
  const sitemap='<urlset><url><loc>'+origin+'/</loc></url><url><loc>'+origin+'/products</loc></url><url><loc>'+origin+'/products/lemonbalm10.html</loc></url><url><loc>'+origin+'/project.html</loc></url></urlset>';
  const html=p=>'<html><head><link rel="canonical" href="'+origin+p+'"></head><body><h1>Test</h1>'+('content '.repeat(100))+(p==='/project.html'?'<p>八草屋本店では、自然の中で育った植物を収穫し、乾燥・選別して届けています。</p>':'')+(p==='/'?'<p>八草屋本店の自然乾燥ハーブティー。レモンバームやヨモギなど、植物ごとの個性を、一杯のお茶に。</p>':'')+'</body></html>';
  let stored=null, dynamicCalls=0, writes=0, fail=false, version='1';
  const bucket={async head(){return stored&&{etag:'current'}}, async put(key,payload){stored=payload;writes++;return {etag:'current'}}, async get(){return stored&&{size:stored.length,json:async()=>JSON.parse(stored)}}};
  const dynamic={async fetch(req){dynamicCalls++;const p=new URL(req.url).pathname;
    if(fail&&p==='/products')return new Response('failure',{status:503});
    if(p==='/sitemap.xml')return new Response(sitemap,{headers:{'content-type':'application/xml'}});
    if(p==='/robots.txt')return new Response('User-agent: *\nDisallow: /admin/\nDisallow: /api/\nAllow: /api/media/\nSitemap: '+origin+'/sitemap.xml\n',{headers:{'content-type':'text/plain'}});
    return new Response(html(p),{headers:{'content-type':'text/html'}});
  }};
  const worker=staticStorefrontRuntime(dynamic,()=>{},async()=>version,async req=>{if(req.headers.get('x-test-admin')!=='yes')throw Error('denied');});
  const env={PRODUCTION_ADMIN_ORIGIN:'https://admin.example.test',SITE_URL:origin,STOREFRONT_STATIC_BUILD:'1',STOREFRONT_STATIC_READ:'1',PRODUCTION_STOREFRONT_ENABLED:'1',STOREFRONT_SNAPSHOTS:bucket};
  const publish = (host=env.PRODUCTION_ADMIN_ORIGIN,authorized=true) => worker.fetch(new Request(host+'/api/admin/storefront/static-publication',{method:'POST',headers:authorized?{'x-test-admin':'yes'}:{}}),env,{});
  assert.equal((await publish(origin)).status,404);
  assert.equal((await publish(env.PRODUCTION_ADMIN_ORIGIN,false)).status,403);
  await worker.scheduled({cron:'*/5 * * * *'},env,{});assert.equal(writes,0);
  assert.equal((await publish()).status,200);assert.equal(writes,1);
  assert.equal((await publish()).status,200);assert.equal(writes,1);
  const before=dynamicCalls;
  for(const p of ['/','/products','/products/lemonbalm10.html','/robots.txt','/sitemap.xml','/project.html','/contact.html','/tokushoho.html','/privacy-policy.html']) {
    const r=await worker.fetch(new Request(origin+p),env,{});assert.equal(r.status,200);assert.equal(r.headers.get('x-yasoya-storefront'),'static-snapshot');
  }
  assert.equal(dynamicCalls,before);
  for (const p of ['/','/project.html']) {
    const body=await (await worker.fetch(new Request(origin+p),env,{})).text();
    assert.equal(body.split('id="yasoya-reading-visibility"').length,2);
    assert.ok(body.includes('.v23-reveal,.v41-reveal{opacity:1!important'));
  }
  const productBody=await (await worker.fetch(new Request(origin+'/products/lemonbalm10.html'),env,{})).text();
  assert.ok(!productBody.includes('yasoya-reading-visibility'));
  const robotText = await (await worker.fetch(new Request(origin+'/robots.txt'),env,{})).text();
  assert.equal(robotText.split('Allow: /api/inventory$').length,2);
  assert.ok(robotText.includes('Disallow: /api/\n'));
  assert.ok(robotText.includes('Disallow: /admin/\n'));
  assert.ok(robotText.includes('Allow: /api/media/\n'));
  assert.ok(!robotText.includes('Allow: /api/quote'));
  const homeText = await (await worker.fetch(new Request(origin+'/'),env,{})).text();
  assert.ok(homeText.includes('愛知県西尾市で育ったレモンバームやヨモギを収穫し、自然乾燥させてお届けします。土を耕さず、肥料を施さない自然農を大切に。植物ごとの香りと味わいを、日々の一杯のお茶に。'));
  assert.equal(homeText.split('植物ごとの香りと味わいを').length,2);
  for (const p of ['/project','/project/','/project.html/','/contact','/contact/','/tokushoho','/privacy-policy']) {
    const r=await worker.fetch(new Request(origin+p+'?utm_source=test'),env,{});
    assert.equal(r.status,301);assert.equal(r.headers.get('location'),origin+(p.replace(/\/$/,'').replace(/\.html$/,'')+'.html')+'?utm_source=test');
  }
  for (const p of ['/project.html','/contact.html','/tokushoho.html','/privacy-policy.html']) {
    const r=await worker.fetch(new Request(origin+p),env,{});
    const body=await r.text();
    assert.equal([...body.matchAll(/rel="canonical"/g)].length,1);
    assert.ok(body.includes('href="'+origin+p+'"'));
    if (p==='/project.html') {assert.ok(body.includes('愛知県西尾市の古民家での暮らし'));assert.equal(body.split('土を耕さず').length,2);}
  }
  assert.ok((await (await worker.fetch(new Request(origin+'/sitemap.xml'),env,{})).text()).includes(origin+'/project.html'));
  const head=await worker.fetch(new Request(origin+'/',{method:'HEAD'}),env,{});assert.equal(await head.text(),'');
  const alias=await worker.fetch(new Request(origin+'/products.html?utm_source=test'),env,{});assert.equal(alias.status,301);assert.equal(alias.headers.get('location'),origin+'/products?utm_source=test');
  for(const p of ['/api/catalog','/checkout','/admin/','/products/new.html','/?preview=1']) {const r=await worker.fetch(new Request(origin+p),env,{});assert.equal(r.headers.get('x-yasoya-storefront'),null);}
  const old=stored;fail=true;assert.equal((await publish()).status,503);assert.equal(stored,old);
  fail=false;const stale=JSON.parse(stored);stale.builtAt=0;stored=JSON.stringify(stale);
  assert.equal((await worker.fetch(new Request(origin+'/'),env,{})).headers.get('x-yasoya-storefront'),'static-snapshot');
  env.STOREFRONT_STATIC_READ='0';stored=old;
  assert.equal((await worker.fetch(new Request(origin+'/'),env,{})).headers.get('x-yasoya-storefront'),null);
  console.log('Static storefront mock tests passed');
}
await test();
if (!process.argv.includes('--test-only')) await compile();
