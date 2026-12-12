# BidSmith release verification · 12 December 2026

Baseline Git commit 1c28967. This change adds the FTS worker and the public-release search journey. Release decision: hold the closed preview. Azure Cloud Shell verification used read-only queries. DNS and live payments remain outside this release.

| Stage | Implemented and evidence | Remaining acceptance |
|---|---|---|
| 01 Infrastructure | Existing deployment scripts target UK South. Handover names subscription Bidsmith, rg-bidsmith-uk-prod, acrbidsmithh93e18288 and bidsmith-foundation. | Live inventory confirmed PostgreSQL bidsmith-pg-93e18288 (16, Ready, public network access Disabled), Document Intelligence di-bidsmith-93e18288 and private endpoints. Monitoring configuration and cost review remain open. |
| 02 Foundation | React/Vite, FastAPI, managed-identity PostgreSQL configuration. Local build and foundation API tests pass. | Confirmed bidsmith-foundation Running with latest ready revision bidsmith-foundation--y3hvhpr. Preview request and release-to-commit mapping remain unverified. |
| 03 Models | Existing smoke script calls bidsmith-worker, bidsmith-master and bidsmith-embedding. Azure reports Succeeded for all three deployments and for the latest bidsmith-ai-smoke job execution. | Verify model versions, quota and production workflow usage. |
| 04 CDM and dataset | Migration 001 applied to disposable PostgreSQL 16.2. FTS returned 59 rows across three pages for 6 January 2025 UTC; 57 distinct stored revisions. Partial-run replay, successful checkpoint reuse, dump, restore and title search verified. | Full historical backfill, recurring schedule, Azure RLS and restore drill. |
| 05 Documents | Existing CDM includes files, extractions and citations. | Upload, scanning, OCR, page citations, embedding and retrieval acceptance. |
| 06 AI and compliance | Smoke script and schema exist. | Product orchestration, human approval, authoritative tracker updates and audit verification. |
| 07 Product | Azure-mode opportunities endpoint reads CDM. React search, pagination, source links and release details added. Local sandbox retains its sample. | Browser acceptance, remaining workspace workflows and authenticated Azure integration. |
| 08 Identity and billing | Existing OIDC and per-owner CRUD; local persona tests pass. Pricing page says prices are undecided. | Entra registration and recovery, organisation roles, approved Stripe test price IDs, checkout, webhook and entitlement acceptance. |
| 09 Verification | FastAPI tests cover CSRF, validation, account isolation and logout. PostgreSQL restore and retrieval exercised locally. | Hosted security, retention, capacity, recovery and end-to-end testing. |
| 10 Release | Vite production build passes. | Azure deployment and rollback proof, preview URL, domain and TLS verification, owner sign-off. |

## Run the worker

Use the existing private-network worker identity with WORK_CLIENT, PGHOST and PGDATABASE. Run from the container working directory with the release image:

    python -m pipelines.sync --from 2021-01-01T00:00:00Z

Keep the same historical start for subsequent runs. The worker follows official pagination links within fixed update windows, uses a session advisory lock, commits pages independently, stores source URLs and hashes, and resumes completed windows. A failure leaves its window eligible for replay. Use --until with a timezone-aware cutoff for bounded validation. Review procurement.ingestion_runs and reconcile rows and distinct revisions. Retrieval of a publication does not establish that its tender is still open.

## Release evidence still required

Capture Azure resource inventory and private preview revision, model usage and failure metrics, RLS behaviour under actual service identities, a database backup restore into an isolated target, private end-to-end results and rollback evidence. Confirm prices before configuring Checkout. Owner approval is required for material new spend, public launch and live charging.
