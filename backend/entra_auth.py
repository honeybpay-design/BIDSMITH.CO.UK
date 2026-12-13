"""Strict Microsoft Entra External ID (CIAM) OIDC validation for BidSmith."""
from urllib.parse import parse_qs, parse_qsl, urlencode, urlparse, urlunparse
import hmac
import re
import uuid


def canonical_tenant(tenant_id: str) -> str:
    try:
        return str(uuid.UUID(str(tenant_id))).lower()
    except (ValueError, TypeError, AttributeError):
        raise ValueError("ENTRA_TENANT_ID must be a tenant UUID") from None


def canonical_domain(tenant_domain: str) -> str:
    value = str(tenant_domain or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*\.onmicrosoft\.com", value):
        raise ValueError("ENTRA_TENANT_DOMAIN must be the External ID tenant onmicrosoft.com domain")
    return value


def tenant_subdomain(tenant_domain: str) -> str:
    return canonical_domain(tenant_domain).split(".", 1)[0]


def expected_issuer(tenant_id: str) -> str:
    tid = canonical_tenant(tenant_id)
    return f"https://{tid}.ciamlogin.com/{tid}/v2.0"


def accepted_issuers(tenant_id: str) -> set[str]:
    issuer = expected_issuer(tenant_id)
    return {issuer, issuer + "/"}


def expected_discovery_url(tenant_id: str, tenant_domain: str, client_id: str) -> str:
    domain = canonical_domain(tenant_domain)
    host = f"{tenant_subdomain(domain)}.ciamlogin.com"
    return f"https://{host}/{domain}/v2.0/.well-known/openid-configuration?appid={client_id}"


def _valid_https_host(url: str, allowed_hosts: set[str]):
    parsed = urlparse(str(url or ""))
    if (
        parsed.scheme != "https"
        or parsed.hostname not in allowed_hosts
        or parsed.username is not None
        or parsed.password is not None
        or parsed.port not in (None, 443)
        or parsed.fragment
    ):
        raise ValueError("Untrusted Microsoft Entra External ID endpoint")
    return parsed


def validate_config(tenant_id: str, tenant_domain: str, client_id: str, discovery_url: str) -> None:
    tid = canonical_tenant(tenant_id)
    domain = canonical_domain(tenant_domain)
    host = f"{tenant_subdomain(domain)}.ciamlogin.com"
    parsed = _valid_https_host(discovery_url, {host})
    accepted_paths = {
        f"/{tid}/v2.0/.well-known/openid-configuration",
        f"/{domain}/v2.0/.well-known/openid-configuration",
    }
    if parsed.path not in accepted_paths:
        raise RuntimeError("OIDC_DISCOVERY_URL must be the BidSmith External ID tenant discovery URL")
    query = parse_qs(parsed.query, keep_blank_values=True)
    if query.get("appid") != [client_id] or set(query) != {"appid"}:
        raise RuntimeError("OIDC_DISCOVERY_URL must include the exact registered OIDC_CLIENT_ID as appid")


def validate_discovery_document(document: dict, tenant_id: str, tenant_domain: str) -> None:
    tid = canonical_tenant(tenant_id)
    domain = canonical_domain(tenant_domain)
    if not isinstance(document, dict) or document.get("issuer") not in accepted_issuers(tid):
        raise ValueError("External ID discovery issuer mismatch")

    allowed_hosts = {f"{tenant_subdomain(domain)}.ciamlogin.com", f"{tid}.ciamlogin.com"}
    endpoint_prefixes = (f"/{tid}/oauth2/v2.0/", f"/{domain}/oauth2/v2.0/")

    for field, suffix in (("authorization_endpoint", "authorize"), ("token_endpoint", "token")):
        parsed = _valid_https_host(document.get(field, ""), allowed_hosts)
        if not any(parsed.path.startswith(prefix) for prefix in endpoint_prefixes):
            raise ValueError("External ID OAuth endpoint tenant mismatch")
        if not parsed.path.rstrip("/").endswith("/" + suffix):
            raise ValueError("Unexpected External ID OAuth endpoint")

    jwks = _valid_https_host(document.get("jwks_uri", ""), allowed_hosts)
    jwks_path = jwks.path.rstrip("/")
    if not (
        jwks_path.endswith(f"/{tid}/discovery/v2.0/keys")
        or jwks_path.endswith(f"/{domain}/discovery/v2.0/keys")
        or (jwks.hostname == f"{tid}.ciamlogin.com" and jwks_path.endswith("/discovery/v2.0/keys"))
    ):
        raise ValueError("External ID signing-key endpoint tenant mismatch")


def build_authorization_url(
    endpoint: str,
    client_id: str,
    redirect_uri: str,
    user_flow: str,
    state: str,
    nonce: str,
    challenge: str,
    prompt: str | None = None,
) -> str:
    if not user_flow or len(user_flow) > 128:
        raise ValueError("ENTRA_USER_FLOW must be configured")
    if prompt not in (None, "create", "login"):
        raise ValueError("Unsupported External ID prompt")
    parsed = urlparse(endpoint)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    query.update({
        "p": user_flow,
        "client_id": client_id,
        "response_type": "code",
        "response_mode": "query",
        "redirect_uri": redirect_uri,
        "scope": "openid profile email",
        "state": state,
        "nonce": nonce,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    })
    if prompt:
        query["prompt"] = prompt
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, urlencode(query), ""))


def validate_claims(claims: dict, tenant_id: str, client_id: str, nonce: str, issuer: str | None = None) -> None:
    tid = canonical_tenant(tenant_id)
    if not isinstance(claims, dict):
        raise ValueError("Invalid identity claims")
    if str(claims.get("tid", "")).lower() != tid:
        raise ValueError("Token tenant mismatch")
    trusted_issuer = issuer or expected_issuer(tid)
    if trusted_issuer not in accepted_issuers(tid) or claims.get("iss") != trusted_issuer:
        raise ValueError("Token issuer mismatch")
    audience = claims.get("aud")
    audiences = audience if isinstance(audience, list) else [audience]
    if client_id not in audiences:
        raise ValueError("Token audience mismatch")
    if len(audiences) > 1 and claims.get("azp") != client_id:
        raise ValueError("Authorised party mismatch")
    if claims.get("ver") != "2.0":
        raise ValueError("Only Entra External ID v2.0 ID tokens are accepted")
    if not isinstance(claims.get("sub"), str) or not claims["sub"]:
        raise ValueError("Token subject missing")
    if not isinstance(claims.get("nonce"), str) or not hmac.compare_digest(claims["nonce"], nonce):
        raise ValueError("OIDC nonce mismatch")
