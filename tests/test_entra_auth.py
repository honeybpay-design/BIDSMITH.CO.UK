import pytest
from backend.entra_auth import (
    canonical_tenant, expected_issuer, expected_discovery_url,
    validate_config, validate_discovery_document, validate_claims,
)

TENANT = "fa1b3148-0425-4050-9d91-089aa25522ac"
CLIENT = "bidsmith-client-id"
NONCE = "nonce-value"

def discovery():
    root = f"https://login.microsoftonline.com/{TENANT}/oauth2/v2.0"
    return {
        "issuer": expected_issuer(TENANT),
        "authorization_endpoint": root + "/authorize",
        "token_endpoint": root + "/token",
        "jwks_uri": "https://login.microsoftonline.com/discovery/v2.0/keys",
    }

def claims():
    return {
        "iss": expected_issuer(TENANT), "tid": TENANT, "aud": CLIENT,
        "ver": "2.0", "sub": "stable-subject", "nonce": NONCE,
    }

def test_tenant_is_canonical_uuid():
    assert canonical_tenant(TENANT) == TENANT

def test_invalid_tenant_rejected():
    with pytest.raises(ValueError):
        canonical_tenant("common")

def test_expected_discovery_is_tenant_specific():
    assert expected_discovery_url(TENANT) == f"https://login.microsoftonline.com/{TENANT}/v2.0/.well-known/openid-configuration"

def test_common_endpoint_rejected():
    with pytest.raises(RuntimeError):
        validate_config(TENANT, "https://login.microsoftonline.com/common/v2.0/.well-known/openid-configuration")

def test_valid_config():
    validate_config(TENANT, expected_discovery_url(TENANT))

def test_valid_discovery():
    validate_discovery_document(discovery(), TENANT)

def test_wrong_discovery_issuer_rejected():
    doc = discovery(); doc["issuer"] = "https://login.microsoftonline.com/common/v2.0"
    with pytest.raises(ValueError):
        validate_discovery_document(doc, TENANT)

def test_untrusted_discovery_host_rejected():
    doc = discovery(); doc["token_endpoint"] = "https://attacker.invalid/token"
    with pytest.raises(ValueError):
        validate_discovery_document(doc, TENANT)

def test_wrong_endpoint_tenant_rejected():
    doc = discovery(); doc["authorization_endpoint"] = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"
    with pytest.raises(ValueError):
        validate_discovery_document(doc, TENANT)

def test_valid_claims():
    validate_claims(claims(), TENANT, CLIENT, NONCE)

@pytest.mark.parametrize("key,value", [
    ("tid", "00000000-0000-0000-0000-000000000001"),
    ("iss", "https://login.microsoftonline.com/common/v2.0"),
    ("aud", "another-client"),
    ("ver", "1.0"),
    ("sub", ""),
    ("nonce", "wrong"),
])
def test_invalid_claims_rejected(key, value):
    c = claims(); c[key] = value
    with pytest.raises(ValueError):
        validate_claims(c, TENANT, CLIENT, NONCE)

def test_audience_array_supported():
    c = claims(); c["aud"] = [CLIENT, "other"]
    validate_claims(c, TENANT, CLIENT, NONCE)
