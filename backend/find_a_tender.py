"""Find a Tender (FTS) OCDS read client. Public API, no key, OGL v3.0.

Docs: https://www.find-tender.service.gov.uk/Developer/Documentation
eSender/CDP submission API is intentionally not implemented (licensed key).
"""
from urllib.parse import quote, urlsplit
import httpx

BASE = "https://www.find-tender.service.gov.uk/api/1.0"
STAGES = ("planning", "tender", "award")

class FindATenderError(RuntimeError):
    def __init__(self, status, detail="Find a Tender request failed"):
        super().__init__(detail); self.status = status

def _check_url(url):
    p = urlsplit(url)
    if (p.scheme, p.netloc) != ("https", "www.find-tender.service.gov.uk") or not p.path.startswith("/api/1.0/ocds"):
        raise FindATenderError(502, "Unrecognised Find a Tender URL")
    return url

def _get(path_or_url, params=None, client=None):
    url = _check_url(path_or_url if path_or_url.startswith("https://") else BASE + path_or_url)
    own = client is None
    client = client or httpx.Client(timeout=30, follow_redirects=False,
        headers={"Accept": "application/json", "User-Agent": "BidSmith-FTS/1.0"})
    try:
        r = client.get(url, params=params)
    except httpx.HTTPError as e:
        raise FindATenderError(502, "Find a Tender unreachable") from e
    finally:
        if own: client.close()
    if r.status_code == 404: raise FindATenderError(404, "Notice not found")
    if r.status_code >= 400: raise FindATenderError(502, f"Find a Tender returned {r.status_code}")
    try: return r.json()
    except ValueError as e: raise FindATenderError(502, "Invalid JSON from Find a Tender") from e

def list_releases(updated_from=None, updated_to=None, limit=100, cursor=None, stages=None, client=None):
    if not 1 <= limit <= 100: raise ValueError("limit must be 1-100")
    params = {"limit": limit}
    if updated_from: params["updatedFrom"] = updated_from
    if updated_to: params["updatedTo"] = updated_to
    if cursor: params["cursor"] = cursor
    if stages:
        bad = set(stages) - set(STAGES)
        if bad: raise ValueError(f"Unknown stages: {sorted(bad)}")
        params["stages"] = ",".join(stages)
    return _get("/ocdsReleasePackages", params, client)

def iter_releases(max_pages=10, client=None, **kw):
    """Yield releases following links.next (bounded)."""
    page = list_releases(client=client, **kw)
    for _ in range(max_pages):
        yield from page.get("releases", [])
        nxt = (page.get("links") or {}).get("next")
        if not nxt: return
        page = _get(nxt, client=client)

def get_notice(notice_id, client=None):
    return _get(f"/ocdsReleasePackages/{quote(notice_id, safe='')}", client=client)

def get_ocid_releases(ocid, client=None):
    return _get(f"/ocdsReleasePackages/{quote(ocid, safe='')}", client=client)

def get_record_package(ocid, client=None):
    return _get(f"/ocdsRecordPackages/{quote(ocid, safe='')}", client=client)
