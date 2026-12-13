"""Strict single-tenant Microsoft Entra ID OIDC validation for BidSmith."""
from urllib.parse import urlparse
import hmac
import uuid

AUTHORITY_HOST = "login.microsoftonline.com"

def canonical_tenant(tenant_id: str) -> str:
    try:
        return str(uuid.UUID(str(tenant_id))).lower()
    except (ValueError, TypeError, AttributeError):
        raise ValueError("ENTRA_TENANT_ID must be a tenant UUID") from None

def expected_issuer(tenant_id: str) -> str:
    return f"https://{AUTHORITY_HOST}/{canonical_tenant(tenant_id)}/v2.0"

def expected_discovery_url(tenant_id: str) -> str:
    return expected_issuer(tenant_id) + "/.well-known/openid-configuration"

def validate_config(tenant_id: str, discovery_url: str) -> None:
    expected = expected_discovery_url(tenant_id)
    if discovery_url.rstrip("/") != expected:
        raise RuntimeError("OIDC_DISCOVERY_URL must use the configured single Entra tenant")

def validate_discovery_document(document: dict, tenant_id: str) -> None:
    issuer = expected_issuer(tenant_id)
    if not isinstance(document, dict) or document.get("issuer") != issuer:
        raise ValueError("Entra discovery issuer mismatch")
    for field in ("authorization_endpoint", "token_endpoint", "jwks_uri"):
        parsed = urlparse(str(document.get(field, "")))
        if parsed.scheme != "https" or parsed.hostname != AUTHORITY_HOST:
            raise ValueError("Untrusted Entra discovery endpoint")
    for field in ("authorization_endpoint", "token_endpoint"):
        if f"/{canonical_tenant(tenant_id)}/oauth2/v2.0/" not in urlparse(document[field]).path:
            raise ValueError("Entra endpoint tenant mismatch")

def validate_claims(claims: dict, tenant_id: str, client_id: str, nonce: str) -> None:
    tid = canonical_tenant(tenant_id)
    if not isinstance(claims, dict):
        raise ValueError("Invalid identity claims")
    if str(claims.get("tid", "")).lower() != tid:
        raise ValueError("Token tenant mismatch")
    if claims.get("iss") != expected_issuer(tid):
        raise ValueError("Token issuer mismatch")
    audience = claims.get("aud")
    if client_id not in (audience if isinstance(audience, list) else [audience]):
        raise ValueError("Token audience mismatch")
    if claims.get("ver") != "2.0":
        raise ValueError("Only Entra v2.0 ID tokens are accepted")
    if not isinstance(claims.get("sub"), str) or not claims["sub"]:
        raise ValueError("Token subject missing")
    if not isinstance(claims.get("nonce"), str) or not hmac.compare_digest(claims["nonce"], nonce):
        raise ValueError("OIDC nonce mismatch")
