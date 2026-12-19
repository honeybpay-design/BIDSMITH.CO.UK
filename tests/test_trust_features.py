import io, json, sys, zipfile
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from backend.trust_features import (install, extract_requirements, scan_document,
                                    cited_draft, make_docx, make_pdf, compliance_alerts)

TENDER = ("Suppliers must hold Cyber Essentials certification. "
          "The closing date for submissions is 1 March 2027 and bids must be submitted by noon. "
          "Evidence of insurance of at least GBP 5 million is required. "
          "Quality answers are weighted at 60 percent of the score. "
          "The weather in London is changeable.")
EVIDENCE = ("We hold Cyber Essentials certification renewed in January 2027. "
            "Our insurance cover is GBP 10 million with a UK insurer.")

def test_matrix():
    rows = extract_requirements(TENDER)
    assert len(rows) >= 4
    assert any(r["mandatory"] for r in rows)
    assert any("deadline" in r["categories"] for r in rows)
    assert not any("weather" in r["requirement"] for r in rows)

def test_scan_gates():
    assert scan_document("a.txt", EVIDENCE)["verdict"] == "pass"
    bad = scan_document("a.txt", "hello world this is a test document with key sk_live_1234567890abcdefghij inside")
    assert bad["verdict"] == "blocked"
    assert scan_document("a.txt", "<script>alert(1)</script> some readable words here now")["verdict"] == "blocked"

def test_cited_draft():
    d = cited_draft("What insurance and certification do you hold?",
                    [{"id": "e1", "title": "Certs", "text": EVIDENCE}])
    assert d["status"] == "draft" and "[E1]" in d["answer"]
    assert cited_draft("What is your space programme?",
                       [{"id": "e1", "title": "Certs", "text": EVIDENCE}])["status"] == "insufficient_evidence"

def test_exports():
    manifest = [{"citation": "E1", "evidence_title": "Certs", "evidence_id": "e1"}]
    docx = make_docx("T", "Body [E1]", manifest)
    with zipfile.ZipFile(io.BytesIO(docx)) as z:
        assert "Body [E1]" in z.read("word/document.xml").decode()
    assert make_pdf("T", "Body [E1]", manifest).startswith(b"%PDF")

def test_alerts():
    from datetime import datetime, timezone, timedelta
    soon = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    alerts = compliance_alerts([{"title": "Bid A", "deadline": soon, "status": "Drafting"}],
                               [{"title": "M", "rows": [{"mandatory": True, "status": "open", "requirement": "Must x"}]}],
                               [])
    assert {a["type"] for a in alerts} == {"deadline", "open_mandatory"}

def make_client():
    store, audit_rows = {}, []
    @contextmanager
    def tx():
        yield None
    def fail(code, msg):
        raise HTTPException(code, msg)
    n = [0]
    def put(c, owner, kind, data, id=None):
        n[0] += 1; id = id or f"id{n[0]}"
        data = {**data, "id": id}; store[(owner, kind, id)] = data; return data
    def get(c, owner, kind, id):
        if (owner, kind, id) not in store:
            fail(404, "Not found")
        return store[(owner, kind, id)]
    def save(c, owner, kind, id, data):
        store[(owner, kind, id)] = data
    def list_for(c, owner, kind):
        return [v for (o, k, _), v in store.items() if o == owner and k == kind]
    ctx = {"tx": tx, "actor": lambda req, c: "owner1", "put": put, "save": save, "get": get,
           "list_for": list_for, "now": lambda: "2026-12-19T00:00:00+00:00", "fail": fail,
           "audit_event": lambda c, o, a, t: audit_rows.append(
               {"owner": o, "action": a, "target": t, "created": "2026-12-19T00:00:00+00:00"}),
           "audit_list": lambda c, o: [r for r in audit_rows if r["owner"] == o]}
    put(None, "owner1", "profile", {"name": "Author Ann"}, "owner1")
    app = FastAPI(); install(app, ctx)
    return TestClient(app)

def test_end_to_end():
    client = make_client()
    m = client.post("/v1/tender-reading", json={"title": "Tender", "text": TENDER})
    assert m.status_code == 201 and m.json()["rows"]
    mid, row = m.json()["id"], m.json()["rows"][0]["id"]
    r = client.patch(f"/v1/compliance-matrix/{mid}/rows/{row}", json={"status": "met", "owner": "Ann"})
    assert r.json()["rows"][0]["status"] == "met"
    assert client.post("/v1/document-scan", json={"name": "x.txt", "text": EVIDENCE}).json()["verdict"] == "pass"
    assert client.post("/v1/evidence", json={"title": "Bad", "text": "words here and sk_live_1234567890abcdefghij more words"}).status_code == 422
    ev = client.post("/v1/evidence", json={"title": "Certs", "text": EVIDENCE})
    assert ev.status_code == 201 and "text" not in ev.json()
    d = client.post("/v1/drafts", json={"question": "What insurance cover do you hold?"})
    assert d.status_code == 201 and d.json()["citations"]
    # author cannot review own draft; named reviewer can; export blocked until approved
    assert client.post("/v1/reviews", json={"draft_id": d.json()["id"], "reviewer_name": "Author Ann"}).status_code == 403
    rev = client.post("/v1/reviews", json={"draft_id": d.json()["id"], "reviewer_name": "Reviewer Rob"})
    rid = rev.json()["id"]
    assert client.get(f"/v1/reviews/{rid}/export").status_code == 403
    assert client.post(f"/v1/reviews/{rid}/decision",
                       json={"decision": "approve", "reviewer_name": "Someone Else"}).status_code == 403
    assert client.post(f"/v1/reviews/{rid}/decision",
                       json={"decision": "approve", "reviewer_name": "Reviewer Rob"}).json()["decision"] == "approved"
    docx = client.get(f"/v1/reviews/{rid}/export?format=docx")
    assert docx.status_code == 200 and docx.content[:2] == b"PK"
    pdf = client.get(f"/v1/reviews/{rid}/export?format=pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    trail = client.get("/v1/audit-trail").json()["items"]
    assert any(t["action"] == "review.approved" for t in trail)
    dump = client.get("/v1/export-all")
    assert dump.status_code == 200
    data = json.loads(dump.text)["data"]
    assert data["evidence"] and data["matrix"] and data["review"]
    assert client.get("/v1/compliance-alerts").status_code == 200
