# Production storefront source — 2026-12-11 JST

The `storefront-worker.js` file in this directory is the exact JavaScript module currently deployed to the Cloudflare Worker `yasoya-honten-payments`, serving `https://yasoyahonten.awaiaune.com/`, as verified in the read-only preflight.

- Active version: `c5e91538-ff1d-4ce4-ac2b-acfad28cd68f`
- Module SHA-256: `528646ad73e59c08ba7cd273aedee57b7f909dda402befeac2f69b7fd7ecacbd`
- Module size: 395333 bytes.
- Preflight: https://github.com/awaiaune/yasoyahonten/actions/runs/48644967639
- Branch archive (40 verified refs; expires 2027-03-10 UTC): https://github.com/awaiaune/yasoyahonten/actions/runs/48643787147/artifacts/16454856090

The source was reconstructed entirely from already-public repository files, checked by SHA-256 against the active module, and committed without deploying.

## Safety gates before merging or switching production

This is a verified runtime module, not yet a complete reproducible build. The existing ASSETS binding, admin Worker, D1, runtime settings, secrets, domain routes, and other bindings must remain intact. Do not deploy the legacy `worker/wrangler.jsonc` or replace the running Worker with the old static root. Do not treat the root HTML files as the live storefront.

The Cloudflare token could read Worker domains and subdomain status, but returned 403 for Pages projects and zone Worker routes. Verify the actual Git integration/build triggers, asset sources, staging and validation usage, and admin dependencies before changing the default branch or removing branches. The existing workers.dev endpoint is enabled; version previews are disabled. No Cloudflare configuration has been changed.

Goal: one persistent main branch, short-lived change branches only when needed, one controlled deployment path, and no change to the customer-facing site or commerce functionality during consolidation. Archive history durably before deleting branches; the Actions artifact is time-limited. Do not merge this change until the deployment triggers and complete production preservation plan are reviewed.
