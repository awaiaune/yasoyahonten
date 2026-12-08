// Public URL normalization; never used for internal ASSETS template requests.
const YASOYA_CANONICAL_PATHS = new Map([
  ['/index.html', '/'], ['/products.html', '/products'], ['/products/', '/products'],
  ['/products/lemonbalm', '/products/lemonbalm10.html'],
  ['/products/lemonbalm.html', '/products/lemonbalm10.html'],
  ['/products/lemonbalm/', '/products/lemonbalm10.html'],
  ['/products/yomogi', '/products/yomogi10.html'],
  ['/products/yomogi.html', '/products/yomogi10.html'],
  ['/products/yomogi/', '/products/yomogi10.html']
]);
async function yasoyaSeoRedirect(request, env) {
  const u = new URL(request.url), site = new URL(env.SITE_URL);
  if (!['GET', 'HEAD'].includes(request.method) || u.host !== site.host || /^\/(?:api|admin)(?:\/|$)/.test(u.pathname)) return null;
  const target = YASOYA_CANONICAL_PATHS.get(u.pathname);
  if (target?.startsWith('/products/')) {
    const products = await new Store(env).publicProducts();
    if (!products.some(p => isIndexableProduct(p) && productPath(p) === target)) return null;
  }
  if (!target && u.protocol === site.protocol) return null;
  u.protocol = site.protocol;
  if (target) u.pathname = target;
  return new Response(null, {status: 301, headers: {Location: u.href, 'Cache-Control': 'no-store'}});
}
function yasoyaCanonicalLinks(request, response) {
  if (/^\/(?:checkout|thanks)(?:\.html|\/)?$/.test(new URL(request.url).pathname)) return response;
  if (response.status !== 200 || !response.headers.get('Content-Type')?.includes('text/html') || /^\/(?:api|admin)(?:\/|$)/.test(new URL(request.url).pathname)) return response;
  return new HTMLRewriter().on('a[href]', {element(e) {
    const href = e.getAttribute('href');
    if (!href || href.startsWith('#')) return;
    let u; try {u = new URL(href, request.url);} catch {return;}
    if (u.origin !== new URL(request.url).origin) return;
    const target = YASOYA_CANONICAL_PATHS.get(u.pathname);
    if (target) e.setAttribute('href', target + u.search + u.hash);
  }}).transform(response);
}
