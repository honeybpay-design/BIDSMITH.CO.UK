# Stage 08 — Microsoft Entra External ID customer authentication

## Correct tenant architecture

- Azure subscription and production resources remain in the workforce/resource tenant:
  `fa1b3148-0425-4050-9d91-089aa25522ac`.
- Customer authentication uses the separate Microsoft Entra External ID tenant:
  `c1ff0d20-e48e-4ab1-8b80-40894d3d4be9`.
- Customer tenant domain: `bidsmithcustomers.onmicrosoft.com`.
- Existing customer user flow observed in Entra: `BidSmith-SignUp_SignIn`.
- The Azure Container App's user-assigned managed identity remains in the resource tenant. It is not moved or replaced by the customer identity tenant.

Microsoft External ID uses the tenant's `ciamlogin.com` authority and a tenant-GUID issuer. The discovery URL is app-specific and should be copied from the app registration / Run user flow view, not guessed. The discovery URL normally contains an `appid` query parameter. The application validates the discovery issuer, OAuth endpoints, signing-key host, token tenant, audience, version and nonce.

## Application behaviour

- Server-side confidential web application; Authorization Code + PKCE.
- Adds the configured External ID user-flow policy (`p`) to the authorization request.
- Validates the signed ID token against the issuer published by the External ID tenant.
- Uses the immutable issuer/subject pair as the identity key; email is display/contact data only.
- Stores only a hashed session token in the database; session cookie is HttpOnly, Secure and SameSite=Lax.
- On the first verified sign-up, creates one organisation and an `owner` membership for the verified External ID subject in the same database transaction. Returning users reuse their first active membership; organisation selection for users with multiple memberships is not yet implemented.
- Stores the selected `user_id` and `tenant_id` with the hashed server session and exposes the membership role through `/v1/me`.
- Existing legacy `bs_records` resources remain user-owned; team-directory role labels are not yet delegated authorisation. Do not treat the displayed role as proof that every feature endpoint enforces that role.
- No customer uploads, live AI or billing are enabled by this authentication change.

## Required Container App settings

Set these only after confirming the app registration in the customer tenant and the exact redirect URI:

- `ENTRA_TENANT_ID=c1ff0d20-e48e-4ab1-8b80-40894d3d4be9`
- `ENTRA_TENANT_DOMAIN=bidsmithcustomers.onmicrosoft.com`
- `ENTRA_USER_FLOW`: exact `p` policy value from the registered app's **Run user flow endpoint**. Do not infer it from the portal display label.
- The branded frontend exposes separate **Create account** and **Sign in** actions. Create account sends `prompt=create`; sign-in does not force a prompt. Microsoft-hosted External ID collects the password and verifies the email.
- `OIDC_DISCOVERY_URL`: exact OpenID configuration URL shown for the registered app/user flow; must contain `appid=<OIDC_CLIENT_ID>`.
- `OIDC_CLIENT_ID`: Application (client) ID from the app registration in the customer tenant.
- `OIDC_CLIENT_SECRET`: Key Vault-backed Container App secret reference; never store its value in Git or shell history.
- `PUBLIC_ORIGIN`: current HTTPS Container App origin.
- Redirect URI: `<PUBLIC_ORIGIN>/v1/auth/callback`.

Before applying the database migration, verify the customer-tenant app registration and exact callback URI. The guarded migration command is `bash deploy/stage08-apply-migration.sh` from the repository root; it checks the Azure resource tenant, verifies prerequisite migrations and the API role, applies migration 004 transactionally, and reads back RLS policies and grants. It does not create an organisation or membership. The app registration and client secret were not independently verified by this code change. Do not switch the live app from `catalog` to `azure` until the exact application ID, user-flow policy, redirect URI, Key Vault reference, database migrations and first-owner membership have been verified.

## Database and release gates

Migration 004 is applied by a migration owner only after migrations 001–003. It limits identity lookup to the verified issuer/subject digest, permits the API to create a workspace and an `owner` membership only for the current verified user/session context, and binds the session to that user and tenant. It replaces the earlier broad membership-discovery policy from Stage07. Migration 001–003 must already be applied and their service-identity grants verified.

The existing API image is still `catalog` mode and intentionally returns 503 for authentication and readiness. Stage08 code is not live until a reviewed image is built and deployed. Live sign-up/sign-in, logout, session expiry, first-owner creation, cross-user isolation, account recovery, multi-membership selection and hosted security tests are mandatory before Stage08 can be marked complete.

## Not performed by this PR

No app registration creation, client-secret creation, Key Vault write, Container App configuration change, production deployment, Stripe setup, DNS change or customer-data activation.


## Microsoft references

- [External ID authorization endpoints and issuer format](https://learn.microsoft.com/en-us/entra/external-id/customers/migrate-from-cognito-to-external-id)
- [External ID user-flow discovery URL and app association](https://learn.microsoft.com/en-us/entra/external-id/customers/how-to-test-user-flows)
- [Test a sign-up and sign-in user flow](https://learn.microsoft.com/en-us/entra/external-id/customers/how-to-test-user-flows)
- [External ID custom URL domains and authorization endpoints](https://learn.microsoft.com/en-us/entra/external-id/customers/how-to-custom-url-domain)
