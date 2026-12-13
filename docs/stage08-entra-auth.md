# Stage08 — Single-tenant Microsoft Entra authentication

## Scope
- Require the explicitly verified Bidsmith Entra tenant UUID: `fa1b3148-0425-4050-9d91-089aa25522ac`.
- Require the exact tenant-specific v2.0 OIDC discovery URL. Reject `common`, `organizations`, personal Microsoft accounts, mismatched discovery issuers, non-Microsoft endpoints, wrong `tid`, wrong `iss`, wrong `aud`, wrong token version and nonce mismatch.
- Keep Authorization Code + PKCE, state, nonce, HttpOnly/Secure/SameSite=Lax session cookie and same-origin mutation checks.
- On successful callback, insert only the verified issuer/subject identity mapping. A narrow RLS INSERT policy requires the server-set actor digest to equal SHA-256(issuer|subject).
- Do not automatically grant a tenant membership or role. Membership assignment is a separate, explicit owner-controlled provisioning step.
- No client secret, access token, ID token, PII, customer data or logs are stored in Git.

## Required Azure configuration (not applied by this PR)
- `ENTRA_TENANT_ID=fa1b3148-0425-4050-9d91-089aa25522ac`
- `OIDC_DISCOVERY_URL=https://login.microsoftonline.com/fa1b3148-0425-4050-9d91-089aa25522ac/v2.0/.well-known/openid-configuration`
- `OIDC_CLIENT_ID`: Application (client) ID from the dedicated BidSmith app registration.
- `OIDC_CLIENT_SECRET`: resolve from Azure Key Vault / Container Apps secret reference; never put the value in Git or shell history.
- `PUBLIC_ORIGIN`: the exact current HTTPS preview origin; add the future `.co.uk` callback only after the domain is bound and approved.

## Not included
- No app registration creation, client secret creation, Key Vault writes, Container App environment changes, production route, Stripe billing, customer upload, or domain/DNS change.
- Real Entra sign-in must be verified with the actual app registration and redirect URI before enabling Azure mode.
- First tenant owner membership must be provisioned explicitly by a controlled admin procedure; login alone never grants access.
