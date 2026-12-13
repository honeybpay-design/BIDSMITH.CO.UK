import pytest
from urllib.parse import parse_qs, urlsplit

from backend.entra_auth import (
    canonical_tenant, expected_issuer, expected_discovery_url,
    validate_config, validate_discovery_document, validate_claims,
    build_authorization_url,
)

TENANT = "c1ff0d20-e48e-4ab1-8b80-40894d3d4be9"
RESOURCE_TENANT = "fa1b3148-0425-4050-9d91-089aa25522ac"
DOMAIN = "bidsmithcustomers.onmicrosoft.com"
CLIENT = "bidsmith-client-id"
NONCE = "nonce-value"
FLOW = "BidSmith-SignUp_SignIn"


def discovery(issuer=None):
    root = f"https://{TENANT}.ciamlogin.com/{TENANT}/oauth2/v2.0"
    return {
        "issuer": issuer or expected_issuer(TENANT),
        "authorization_endpoint": root + "/authorize",
        "token_endpoint": root + "/token",
        "jwks_uri": f"https://{TENANT}.ciamlogin.com/{TENANT}/discovery/v2.0/keys",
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


def test_customer_issuer_uses_ciam_guid_host():
    assert expected_issuer(TENANT) == f"https://{TENANT}.ciamlogin.com/{TENANT}/v2.0"
    assert expected_issuer(TENANT) != f"https://login.microsoftonline.com/{RESOURCE_TENANT}/v2.0"


def test_expected_discovery_url_uses_customer_tenant_and_client():
    assert expected_discovery_url(TENANT, DOMAIN, CLIENT) == (
        f"https://bidsmithcustomers.ciamlogin.com/{DOMAIN}/v2.0/"
        f".well-known/openid-configuration?appid={CLIENT}"
    )


def test_valid_config_domain_path():
    validate_config(TENANT, DOMAIN, CLIENT, expected_discovery_url(TENANT, DOMAIN, CLIENT))


def test_valid_config_guid_path():
    url = f"https://bidsmithcustomers.ciamlogin.com/{TENANT}/v2.0/.well-known/openid-configuration?appid={CLIENT}"
    validate_config(TENANT, DOMAIN, CLIENT, url)


@pytest.mark.parametrize("url", [
    f"https://login.microsoftonline.com/{RESOURCE_TENANT}/v2.0/.well-known/openid-configuration",
    f"https://bidsmithcustomers.ciamlogin.com/common/v2.0/.well-known/openid-configuration?appid={CLIENT}",
    f"https://attacker.invalid/{TENANT}/v2.0/.well-known/openid-configuration?appid={CLIENT}",
    f"https://bidsmithcustomers.ciamlogin.com/{DOMAIN}/v2.0/.well-known/openid-configuration?appid=wrong-client",
])
def test_wrong_discovery_config_rejected(url):
    with pytest.raises((RuntimeError, ValueError)):
        validate_config(TENANT, DOMAIN, CLIENT, url)


def test_wrong_customer_domain_rejected():
    with pytest.raises(ValueError):
        validate_config(TENANT, "other.onmicrosoft.com", CLIENT, expected_discovery_url(TENANT, DOMAIN, CLIENT))


def test_valid_discovery():
    validate_discovery_document(discovery(), TENANT, DOMAIN)


def test_discovery_issuer_with_trailing_slash_is_used_exactly():
    issuer = expected_issuer(TENANT) + "/"
    validate_discovery_document(discovery(issuer), TENANT, DOMAIN)
    c = claims()
    c["iss"] = issuer
    validate_claims(c, TENANT, CLIENT, NONCE, issuer=issuer)


def test_wrong_discovery_issuer_rejected():
    doc = discovery()
    doc["issuer"] = f"https://login.microsoftonline.com/{RESOURCE_TENANT}/v2.0"
    with pytest.raises(ValueError):
        validate_discovery_document(doc, TENANT, DOMAIN)


def test_untrusted_discovery_host_rejected():
    doc = discovery()
    doc["token_endpoint"] = "https://attacker.invalid/token"
    with pytest.raises(ValueError):
        validate_discovery_document(doc, TENANT, DOMAIN)


def test_wrong_endpoint_tenant_rejected():
    doc = discovery()
    doc["authorization_endpoint"] = f"https://{TENANT}.ciamlogin.com/common/oauth2/v2.0/authorize"
    with pytest.raises(ValueError):
        validate_discovery_document(doc, TENANT, DOMAIN)


def test_workforce_endpoint_rejected():
    doc = discovery()
    doc["jwks_uri"] = "https://login.microsoftonline.com/discovery/v2.0/keys"
    with pytest.raises(ValueError):
        validate_discovery_document(doc, TENANT, DOMAIN)


def test_authorization_url_includes_customer_user_flow_and_pkce():
    url = build_authorization_url(
        discovery()["authorization_endpoint"], CLIENT,
        "https://bidsmith-foundation.example/v1/auth/callback",
        FLOW, "state-value", NONCE, "challenge-value",
    )
    q = parse_qs(urlsplit(url).query)
    assert q["p"] == [FLOW]
    assert q["client_id"] == [CLIENT]
    assert q["response_type"] == ["code"]
    assert q["response_mode"] == ["query"]
    assert q["code_challenge_method"] == ["S256"]
    assert q["code_challenge"] == ["challenge-value"]
    assert q["state"] == ["state-value"]
    assert q["nonce"] == [NONCE]


def test_sign_up_authorization_url_uses_prompt_create():
    url = build_authorization_url(
        discovery()["authorization_endpoint"], CLIENT,
        "https://bidsmith-foundation.example/v1/auth/callback",
        FLOW, "state-value", NONCE, "challenge-value", prompt="create",
    )
    q = parse_qs(urlsplit(url).query)
    assert q["prompt"] == ["create"]
    assert q["p"] == [FLOW]


def test_sign_in_authorization_url_does_not_force_prompt():
    url = build_authorization_url(
        discovery()["authorization_endpoint"], CLIENT,
        "https://bidsmith-foundation.example/v1/auth/callback",
        FLOW, "state-value", NONCE, "challenge-value",
    )
    q = parse_qs(urlsplit(url).query)
    assert "prompt" not in q


def test_unsupported_authorization_prompt_rejected():
    with pytest.raises(ValueError):
        build_authorization_url(
            discovery()["authorization_endpoint"], CLIENT,
            "https://bidsmith-foundation.example/v1/auth/callback",
            FLOW, "state-value", NONCE, "challenge-value", prompt="signup",
        )


def test_valid_claims():
    validate_claims(claims(), TENANT, CLIENT, NONCE)


@pytest.mark.parametrize("key,value", [
    ("tid", RESOURCE_TENANT),
    ("iss", f"https://login.microsoftonline.com/{RESOURCE_TENANT}/v2.0"),
    ("aud", "another-client"),
    ("ver", "1.0"),
    ("sub", ""),
    ("nonce", "wrong"),
])
def test_invalid_claims_rejected(key, value):
    c = claims()
    c[key] = value
    with pytest.raises(ValueError):
        validate_claims(c, TENANT, CLIENT, NONCE)


def test_audience_array_requires_authorised_party():
    c = claims()
    c["aud"] = [CLIENT, "other"]
    with pytest.raises(ValueError):
        validate_claims(c, TENANT, CLIENT, NONCE)
    c["azp"] = CLIENT
    validate_claims(c, TENANT, CLIENT, NONCE)
