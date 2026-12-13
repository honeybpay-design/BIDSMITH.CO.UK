# BidSmith release verification · 13 December 2026

This report distinguishes committed code, synthetic integration tests, live Azure observations and production acceptance. A stage is not complete merely because a commit or resource exists. Current release decision: **NOT READY FOR CUSTOMER PRODUCTION / DO NOT OPEN PUBLIC SIGN-UP OR BILLING**.

## Live Azure observations from the current Cloud Shell session

- Subscription: `73902854-4738-4fc7-9e64-cdd6f8cfb6e3` (Bidsmith), workforce/resource tenant `fa1b3148-0425-4050-9d91-089aa25522ac`.
- Resource group: `rg-bidsmith-uk-prod`; region: UK South.
- Container App: `bidsmith-foundation`; current image observed: `acrbidsmith93e18288.azurecr.io/bidsmith-foundation:catalog-467787f-20261213003354`.
- Runtime mode: `BIDSMITH_MODE=catalog`; database host `bidsmith-pg-93e18288.postgres.database.azure.com`; database `bidsmith`; API identity `id-bidsmith-api`.
- Catalog database endpoint returned HTTP 200 with live Find a Tender records. This proves the catalog read path used by that endpoint works; it does not prove all CDM tables, RLS, documents, AI or customer CRUD are ready.
- `/health/ready` returned HTTP 503 by design in `catalog` mode. `/v1/auth/login` also returned HTTP 503 by design because sign-in is disabled outside `azure` mode.
- `/openapi.json` returned the frontend HTML because FastAPI OpenAPI routes are disabled in this build; this is not an OpenAPI JSON endpoint.
- Container App environment output contained no OIDC tenant/client configuration. Key Vault metadata listing returned Forbidden to the interactive CLI principal; the API managed identity has a separately observed Key Vault Secrets User assignment. The interactive user's 403 is not evidence that the managed identity can or cannot read a secret.
- No Container App setting, secret, resource, DNS record or production data was changed during this review.

## Stage status

| Stage | Honest status | Evidence and remaining acceptance |
|---|---|---|
| 01 — Azure Infrastructure | PARTIAL | Azure resource group, Container Apps, PostgreSQL, Key Vault, identities and private-network resources exist. Monitoring, alerting, backup/restore drill, cost baseline and final inventory remain to be verified. |
| 02 — Frontend + Backend Foundation | PARTIAL | React/Vite and FastAPI are deployed. Current running image is the catalog build, not the complete customer-production application. Hosted CRUD, auth and deployment-to-commit mapping remain unverified. |
| 03 — Astra + Terra + Embedding | PARTIAL | Prior Azure verification reported model deployments and smoke job succeeded. Model versions, quotas, live product orchestration, embedding index and production data governance remain unverified. |
| 04 — Database + CDM + Dataset | PARTIAL / CATALOG PATH WORKS | Current catalog API returned HTTP 200 with live public tender data. Prior tests covered a bounded dataset and disposable restore. Full historical coverage, scheduled checkpoint coverage, production RLS, migration inventory and restore drill remain open. |
| 05 — CDR + OCR + RAG | SYNTHETIC IMPLEMENTATION ONLY | Repository contains a closed synthetic document workflow and CDR/OCR path. Customer upload, quarantine, malware/CDR acceptance on hostile files, tenant-specific storage/search, production RAG and retrieval acceptance are not enabled. |
| 06 — AI Orchestration + Compliance | SYNTHETIC IMPLEMENTATION ONLY | Astra/Terra orchestration and deterministic evidence gates are synthetic fixtures. Authoritative legislation ingestion, reviewed policy versions, tenant-scoped RAG, durable production runs and independently verified human approval are not complete. |
| 07 — Production Frontend + Backend | PARTIAL / SYNTHETIC REVIEW UI | Evidence Review UI and versioned synthetic review workflow exist in source. Full customer bid workflows, real organisation membership/roles, document dispatch, export, browser E2E and authenticated Azure acceptance remain open. |
| 08 — Authentication + Stripe | CODE + LOCAL TESTS PASS / NOT DEPLOYED | The single retained branch `stage08/ciam-customer-identity` now has separate branded Create account and Sign in actions, External ID `prompt=create` for sign-up, state-specific HttpOnly flow cookies, first verified-user organisation + Owner membership provisioning, session-to-membership binding, RLS policies and migration-runner checks. The user ran `python3 -m compileall -q backend` successfully, all 29 `tests/test_entra_auth.py` tests passed, `npm ci` reported 0 vulnerabilities, and Vite production build succeeded on commit `a84fd4ef`. That build warned that the main JS chunk was 750.80 kB (>500 kB). A follow-up route-level code-splitting change is committed as `982c65b`, with a second manual vendor-chunk split in `4e98801` after the first rebuild still reported a 509.88 kB main chunk. The user subsequently installed `backend/requirements.txt`; after commit `fdd8b9d` added a dialect-aware database-context helper, the user reran the complete suite on commit `1d206d8`: Python syntax passed and **96 tests passed, 0 failed** (one non-blocking Starlette/AnyIO deprecation warning). The focused CIAM suite had previously passed 29 tests. The Vite production build passed with the largest framework chunk at 430.20 kB and no oversized-chunk warning; npm audit reported 0 vulnerabilities. These are local repository checks, not hosted Azure acceptance. Customer-tenant Graph token acquisition still fails because the current Cloud Shell session is signed into the workforce/resource tenant; no Customer Tenant app registration was read or changed. Pull request #2 is closed and unmerged because the repository's AWS Amplify preview integration attempted a build and reported `BUILD_FAILED`; BidSmith's approved deployment target is Azure. Do not reopen that PR until the AWS Amplify preview integration is disabled or confirmed harmless. The customer app registration, exact discovery URL, Key Vault secret reference, migration 004 application and live sign-up/sign-in remain unverified. Stripe is not implemented. No production deployment has occurred. |
| 09 — Security + Production Testing | NOT COMPLETE | Hosted threat tests, RLS tests under actual service identities, tenant isolation, session lifecycle, retention, capacity, restore and rollback evidence remain mandatory. |
| 10 — Go Live | BLOCKED | No customer production launch, public sign-up, live billing or DNS cutover is authorised by this report. |

## Immediate release sequence

1. Keep the verified `1d206d8` source on `stage08/ciam-customer-identity`; do not merge the closed PR or change the running catalog app. First disable or confirm harmless the AWS Amplify preview integration, then create a fresh Azure-targeted review path if required.
2. Verify the customer-tenant app registration, exact user-flow policy, discovery URL, redirect URI and Key Vault secret reference.
3. Review and apply the database identity migration using the dedicated migration owner; verify runtime grants and first-owner membership.
4. Run hosted login/logout/session, account isolation and RLS tests in a separate non-customer pilot.
5. Complete real document, AI, compliance, billing and operational acceptance before any public launch.

## Guardrails

Do not change the current catalog runtime to `azure` until all required database tables, grants, identity configuration and membership provisioning are verified. Do not expose secrets, weaken private networking, grant the runtime identity database-admin rights, change DNS, enable live Stripe charges or use real customer documents during synthetic tests.
