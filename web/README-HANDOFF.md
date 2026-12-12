# BidSmith front end — hand-off for the back-end team

Source: *BidSmith 2027 Platform Blueprint* (design edition v1.0, 28 November 2026 — proposed, not deployed).
Owner: Honey-B2024 Ltd. This package is the **customer-facing front end** (marketing site + `/workspace` app).
It is a working prototype of the screens; the real data layer is the back end described in the blueprint.

## 1. Run it

```bash
npm install
npm run dev        # http://localhost:5173
npm run build      # production bundle in dist/
```

Stack: React 19, React Router 7, Tailwind CSS 4, Vite 6, lucide-react. Plain JSX (the blueprint says
React + TypeScript for `apps/web`; converting `.jsx` → `.tsx` is mechanical).

* Images are in `public/static/` and referenced as `/static/<file>`.
* `import X from "icon:arrow-right"` is resolved by a tiny plugin in `vite.config.js` (maps to lucide-react).
* Typefaces (Google Sans, Roboto, Roboto Mono) load from one `<link>` in `index.html`.
* Theme tokens (white / black / sky blue) live in the `@theme` block of `src/index.css`.

## 2. Routes

| Route | Purpose |
|---|---|
| `/` `/platform` `/compliance-tracker` `/trust` `/pricing` `/preview` `/early-access` | Marketing site (shared Layout in `src/components/Layout.jsx`) |
| `/privacy` `/terms` `/accessibility` `/cookies` | Legal pages (footer links; the Contact link goes to the form on `/early-access#contact`) |
| `/workspace` | Separate app shell (no marketing header/footer): sign-in, then Dashboard / Bids / Team / Settings |

## 3. The data layer (already prepared)

All data access goes through one file: `src/lib/api.js`. In this package it talks **only** to your API and has no dependency on the preview store.

* The base URL comes from `import.meta.env.VITE_API_URL` (public value). Copy `.env.example` to `.env` and set it. No address is hard-coded.
* Requests send the session cookie (`credentials: "include"`, so configure CORS with credentials for the front-end origin) and an `X-Correlation-Id` header.
* The screens call `api.opportunities.list()`, `api.bids.list/create/update/remove()`, `api.team.*`, `api.earlyAccess.submit()` and `api.auth.*`. Change a route or field name in this one file.
* Never put a secret in the front end. Entra client and tenant IDs are public values.

### Contract the screens expect

**`GET /v1/opportunities`** → `200` with either an array or `{ "items": [...] }`. Each item:

```json
{
  "id": "NB-0412",
  "title": "string",
  "buyer": "string",
  "category": "Goods | Services | Works",
  "cpv": "string",
  "regime": "string (e.g. Procurement Act 2023)",
  "deadline": "display text, e.g. 21 Jan 2027, 12:00",
  "value": "display text, e.g. £1.2m",
  "checks": [["Eligibility", "Verified | Needs review | Insufficient evidence", "Short explanation"]],
  "reqs": [["Requirement text", true, "Evidence reference or text", "Verified | Needs review | Insufficient evidence"]]
}
```

See `src/data/sampleOpportunities.js` for exactly what the Preview screen renders today. That file is **sample data only** and is labelled as such on screen; in this package the Preview screen shows the sample banner only when the API is not used, so real data appears without the banner.

**`POST /v1/bids`** — body (JSON), tenant-scoped by the signed-in user, not by anything in the body:

```json
{ "title": "string (required, max 200)", "buyer": "string (max 200)", "deadline": "ISO 8601 or empty string", "status": "Considering | Drafting | In review | Submitted | Awarded | Not awarded", "lead": "string" }
```

Returns `201` with the created bid (`id`, same fields, `created`). `GET /v1/bids` returns the list (array or `{ "items": [...] }`); `PATCH /v1/bids/{id}` accepts any subset of the fields; `DELETE /v1/bids/{id}` returns `204`.

**Other routes used (proposed, not in the blueprint table yet):** `GET /v1/me` (returns `{ id, email, name, organisation }`), `GET /v1/auth/login?return_to=…` (starts the Entra redirect and returns the browser afterwards), `POST /v1/auth/logout`, `GET|POST /v1/team-members`, `PATCH|DELETE /v1/team-members/{id}`, `POST /v1/early-access` (name, email, organisation, role, org_size, bids_per_year, message), `PATCH /v1/me` (name, organisation, job_title, notify_deadlines, notify_team, notify_product; used by Workspace Settings; no notification email is sent yet), `POST /v1/price-alerts` (name, email; the notify-me form on /pricing).

## 4. Sign-in

When `VITE_API_URL` is set, the sign-in panel shows a single “Continue to sign in” button that sends the browser to `GET /v1/auth/login` (your Entra External ID redirect). Keep the same split sign-in layout. Roles come from the token / `/me`:
Owner, Bid Manager, Writer, Reviewer, Viewer (blueprint p.4). Support staff have no default tender access.

## 5. Screen → API map (blueprint p.13)

| Screen | Call | Notes |
|---|---|---|
| Opportunities (planned) | `GET /v1/opportunities` | Show source and update timestamp |
| Bids → Add bid | `POST /v1/bids` | Tenant-scoped; from a notice or manual |
| Bids → list / dashboard | list endpoint for bids (to be added to the contract) | Prototype fields below |
| Document upload (planned) | `POST /v1/documents/uploads` | Short-lived upload token → quarantine |
| Processing status | `GET /v1/jobs/{id}` | Poll; retries must not duplicate results |
| Confirm extracted requirement | `POST /v1/requirements/{id}/confirm` | Human validation, optimistic version check |
| Draft an answer | `POST /v1/answers/draft` | Source IDs, budget, typed response with citations |
| Approve / reject | `POST /v1/reviews` | Exact version; permission and state check |
| Export | `POST /v1/exports` | Only approved, applicable versions |
| Billing | Stripe (hosted checkout / portal) | Webhook `POST /v1/webhooks/stripe` is **server-side only** |
| Team | members endpoints (to be added) | Owner manages membership |

Endpoints marked "to be added" are used by the prototype but are not in the blueprint's table yet.

## 6. Prototype data shapes (what the screens currently expect)

**Bid** — `title`, `buyer`, `deadline` (date), `status`, `lead` (person name).
Prototype statuses: `Considering`, `Drafting`, `In review`, `Submitted`, `Awarded`, `Not awarded`.
The blueprint's workflow is the server-enforced state machine
`draft → intake_review → evidence_ready → drafting → review → approved → exported`
(addendum invalidates dependent approvals). Map the screen labels to those states, and make transitions
server-side, not editable by the browser.

**Team member** — `name`, `email`, `role` (Owner · Bid Manager · Writer · Reviewer · Viewer). No email is sent by the prototype.

**Early-access enquiry** — `name`, `email`, `organisation`, `role`, `org_size`, `bids_per_year`, `message`.

Every record is scoped to its owner/tenant. In production: RBAC + PostgreSQL RLS, deny by default.

## 7. Product rules the UI already follows (keep them)

* AI assists; a reviewer approves the exact version before export. **No autonomous submission.**
* Policy monitoring supports decisions; it is not legal assurance. No guarantee of contract awards.
* No claim of certification or standards conformity that has not been earned.
* Show "Needs review / Insufficient evidence" instead of guessing.
* UK English throughout. Do not log bid content by default.
* Home page separates what is ready to try from what is planned (pilot Q1 2027).

## 8. Security checklist for connecting

* API allows only the site's origin (CORS); public ingress through Front Door + WAF.
* Database and evidence storage are never exposed publicly.
* Stripe keys, model keys and signing secrets stay in Key Vault, never in `VITE_*` variables.
* Show Stripe in test mode only until owner sign-off (blueprint p.16, launch gate).

## 9. Suggested order

1. API skeleton + Entra sign-in (Roadmap Q1 / 01 Foundation).
2. Wire sign-in, Bids and Team to the API; keep the prototype layouts.
3. Document upload and job-status screens (Q1 / 02 Intake).
4. Requirement confirmation, drafting, review, export (Q1–Q2).
5. Billing and quotas (Q2 / 05). Launch needs owner sign-off for live billing and DNS.

## 10. Repository layout (blueprint p.15)

Place this package at `apps/web/` in the `bidsmith-co-uk` repository.
