import httpx, pytest
from backend.find_a_tender import (FindATenderError, get_notice, get_record_package,
    iter_releases, list_releases)

def client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))

def test_list_params_and_pagination():
    seen = []
    def h(req):
        seen.append(str(req.url))
        if "cursor=abc" in str(req.url):
            return httpx.Response(200, json={"releases": [{"ocid": "b"}], "links": {}})
        return httpx.Response(200, json={"releases": [{"ocid": "a"}],
            "links": {"next": "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages?cursor=abc"}})
    rows = list(iter_releases(updated_from="2026-12-01T00:00:00", limit=2, stages=["tender"], client=client(h)))
    assert [r["ocid"] for r in rows] == ["a", "b"]
    assert "updatedFrom=2026-12-01T00%3A00%3A00" in seen[0] and "stages=tender" in seen[0]

def test_notice_and_record_paths():
    urls = []
    def h(req): urls.append(req.url.path); return httpx.Response(200, json={})
    get_notice("093068-2026", client=client(h)); get_record_package("ocds-h6vhtk-029a8d", client=client(h))
    assert urls == ["/api/1.0/ocdsReleasePackages/093068-2026",
                    "/api/1.0/ocdsRecordPackages/ocds-h6vhtk-029a8d"]

def test_validation_and_404():
    with pytest.raises(ValueError): list_releases(limit=101)
    with pytest.raises(ValueError): list_releases(stages=["bogus"])
    with pytest.raises(FindATenderError):
        get_notice("nope", client=client(lambda r: httpx.Response(404, json={})))
