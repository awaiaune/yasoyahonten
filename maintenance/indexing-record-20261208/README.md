# Production indexing repair — 2026-12-08

The production source of truth is the active `yasoya-honten-payments` Worker and its ASSETS binding, **not the old main-branch Worker**. Do not deploy `worker/wrangler.jsonc` as a replacement for the current storefront. This repair is a reversible patch against a fresh download of the running bundle.

## Confirmed findings

- The four advertised HTTPS URLs returned 200, one self canonical, server-rendered content and no noindex before this repair. The live sitemap already contained these four URLs. No claim is made that these findings explain all Search Console exclusions.
- `/index.html` and `/products.html` returned duplicate 200 pages, while public anchors still referenced these aliases.
- `/products/lemonbalm.html` and `/products/yomogi.html` returned 404 despite having current replacement products.
- HTTP requests were rejected with 403 by the Worker host guard rather than redirected to HTTPS.
- Index eligibility depended on sellable checkout mappings/active variants; temporarily stopped but still publicly rendered products were noindexed and excluded from the sitemap.
- Googlebot user-agent simulations matched browser responses. These requests did not originate from verified Googlebot IP addresses.
- Zone security/Bot/WAF setting reads returned API 403 with the available credential. No WAF rule was changed and no claim of verified Googlebot access is made.

## Changes

- One-hop 301 redirects for HTTP and home/collection aliases, plus old lemonbalm/yomogi product URLs when a public replacement exists. Public template assets remain intact and internal ASSETS requests do not redirect.
- Canonical public internal anchors, preserving query parameters and fragments. Checkout and thanks HTML is excluded from the anchor rewrite.
- Stable `/products` canonical independent of static asset routing.
- Published and temporarily stopped public products remain indexable without checkout mappings, active variants, stock or global purchasing permission. Draft, archived and retired products remain unavailable. Purchase eligibility and offer eligibility remain separate and unchanged.
- Existing goldenrod 410 and unknown product 404 remain in effect.

## Safeguards and validation

`maintenance/indexing-20261208/` contains the backup, exact patch, runtime integration tests and activation/rollback scripts. The workflow backs up the actual live bundle and configuration before applying any edits. It preserves ASSETS, inherits every binding strictly and compares complete binding/runtime/settings fingerprints. It never writes D1, inventory, product records, secrets, routes, WAF or the admin Worker, and never submits a payment.

Tests run in Miniflare with the production HTML and product catalog as fixtures. External services are forbidden in fixtures. Checks cover HTML equality except normalized anchors, unchanged cart/checkout/JS/CSS, GET/HEAD redirects, HTTPS normalization, unpublished/retired/missing products, and publication independent of purchase availability.

Post-deploy checks repeat canonical/status/noindex/HTML checks with browser and Googlebot UAs, validate the exact sitemap set and redirects, compare visible text and protected resources, CSP and all binding/settings fingerprints. Any smoke failure restores only this candidate to its recorded exact baseline, provided no concurrent deployment has intervened.

Google chooses when and whether to index eligible pages. Passing technical checks and deploying these fixes does not mean the Search Console indexed count has already changed.

## Deployment receipt

- Original active version: `fc454b59-4ba4-4f46-91d5-b3e91645c013`
- Original bundle SHA-256: `12ecc411449d796bffb483359f85d5528293814f1690148a4b7e603edce9f6ef`
- New production version: `c5e91538-ff1d-4ce4-ac2b-acfad28cd68f` (100%)
- New bundle SHA-256: `528646ad73e59c08ba7cd273aedee57b7f909dda402befeac2f69b7fd7ecacbd`
- Result: `production-verified`; four runtime integration tests passed; all 43 bindings retained.
- [Successful workflow and verification logs](https://github.com/awaiaune/yasoyahonten/actions/runs/47958442618)
- [Original production code/configuration backup](https://github.com/awaiaune/yasoyahonten/actions/runs/47958442618/artifacts/16120849242)
- [Full before/after pages, candidate, backup and deployment receipt](https://github.com/awaiaune/yasoyahonten/actions/runs/47958442618/artifacts/16123190080)
- Artifacts retained for 90 days. The original bundle also remains in `maintenance/home-polish-record-20261123/storefront-worker.js`; the deterministic SEO patch is committed with the release workflow.

## Completed authenticated Cloudflare security review

After the owner signed in on 2026-12-08, the live `awaiaune.com` dashboard confirmed:

- Under Attack Mode: off.
- Bot Fight Mode: off.
- AI Labyrinth: off.
- Search crawler access policy: **Allow (do not block)**; Bot Preference Sync: off.
- Custom security rules: 0/5; rate limiting rules: 0/1; no additional managed rules created in the security-rule list. Cloudflare's built-in default protections remain active.
- Browser Integrity Check: on, retained without weakening security.
- Security Analytics, last 24 hours, Verified Bot Category = Search Engine Crawler: 54 zone-wide requests, **0 mitigated**, 50 served by Cloudflare and 4 by origin. These are dashboard analytics subject to sampling, not a guarantee about every historic or future request.
- A sample request at **2026-12-08 09:30:19 JST** to `yasoyahonten.awaiaune.com/` was categorized as a verified Search Engine Crawler; request details showed **ASN 15169 — Google LLC**, the **Googlebot/2.1** user agent, and **Not mitigated**. Actual Googlebot access was therefore observed independently of the deployment's user-agent simulation. This sample preceded the SEO deployment and establishes access, not successful indexing.

No Googlebot-blocking configuration or mitigation was found in the inspected settings and time window. No WAF/Bot security settings were changed. Review source: Cloudflare dashboard, Security → Settings / Security rules / Analytics; the filtered analytics tab was retained for review.
