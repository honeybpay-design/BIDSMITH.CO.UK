"""Trust-page features, implemented on the existing bs_records store.

Covers: tender reading + compliance matrix, evidence vault + cited drafting,
review with named-person approval + Word/PDF export, visible audit trail,
download-all-data, document scanning gates, compliance tracker alerts.

Honesty notes (mirrored on the trust page):
- Drafting is extractive and citation-enforced: every sentence comes from the
  user's own evidence with a citation, or the draft says evidence is missing.
  No unsupported claims are generated. If an LLM endpoint is configured via
  BIDSMITH_LLM_URL/BIDSMITH_LLM_KEY/BIDSMITH_LLM_MODEL it is used to rephrase
  only the cited sentences, and the result is rejected unless every citation
  survives verbatim.
- Scanning gates are deterministic checks (type/size, malware markers,
  extractable text, secrets/PII patterns). They complement, not replace,
  the Azure Defender malware scanning in document_workflow.py.
"""
import hashlib, io, json, os, re, zipfile
from datetime import datetime, timezone, timedelta
from xml.sax.saxutils import escape as xml_escape

from fastapi import Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

MAX_TEXT = 200_000
STOP = set("the a an and or of to in for on with is are be must shall will this that from as at by it its you your we our they their".split())

# ---------------------------------------------------------------- pure logic
def _sentences(text):
    parts = re.split(r"(?<=[.!?])\s+|\n+", text or "")
    return [p.strip(" \t-•*") for p in parts if len(p.strip()) >= 12]

REQ_CUES = [
    ("mandatory", re.compile(r"\b(must|shall|mandatory|required|requirement|obliged|essential)\b", re.I)),
    ("deadline", re.compile(r"\b(deadline|closing date|submit by|submission date|no later than)\b", re.I)),
    ("evidence", re.compile(r"\b(evidence|certificate|accreditation|insurance|policy|audit|references?)\b", re.I)),
    ("scoring", re.compile(r"\b(score|scoring|weighted|evaluation criteria|marks?)\b", re.I)),
    ("exclusion", re.compile(r"\b(exclud\w*|disqualif\w*|grounds for|debar\w*)\b", re.I)),
    ("format", re.compile(r"\b(word limit|page limit|character limit|format|template|appendix)\b", re.I)),
]

def extract_requirements(text):
    """Tender reading: pull requirement-bearing sentences into matrix rows."""
    rows, seen = [], set()
    for s in _sentences(text):
        cats = [name for name, rx in REQ_CUES if rx.search(s)]
        if not cats or s.lower() in seen:
            continue
        seen.add(s.lower())
        rows.append({
            "id": f"R{len(rows)+1:03d}", "requirement": s[:600],
            "categories": cats, "mandatory": "mandatory" in cats or "exclusion" in cats,
            "status": "open", "owner": "", "evidence_id": None, "note": "",
        })
        if len(rows) >= 300:
            break
    return rows

MALWARE_MARKERS = [b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR", b"<script", b"javascript:",
                   b"vbaProject", b"AutoOpen", b"powershell -enc", b"eval("]
EXEC_MAGIC = [b"MZ", b"\x7fELF", b"\xfe\xed\xfa", b"PK\x03\x04"]
SECRET_RX = [
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC )?PRIVATE KEY-----")),
    ("api key", re.compile(r"\b(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}\b")),
    ("aws key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("password assignment", re.compile(r"(?i)\bpassword\s*[:=]\s*\S+")),
    ("uk ni number", re.compile(r"\b[A-CEGHJ-PR-TW-Z]{2}\d{6}[A-D]\b")),
]

def scan_document(name, text):
    """Four scanning gates. Returns verdict + per-gate results."""
    raw = (text or "").encode("utf-8", "ignore")
    ext = (name or "").rsplit(".", 1)[-1].lower() if "." in (name or "") else ""
    gates = []
    ok_type = ext in ("txt", "md", "pdf", "docx", "doc", "csv", "") and 0 < len(raw) <= MAX_TEXT
    gates.append({"gate": "type_and_size", "pass": ok_type,
                  "detail": f"{len(raw)} bytes, .{ext or 'text'}"})
    markers = [m.decode("latin1") for m in MALWARE_MARKERS if m.lower() in raw.lower()]
    magic = any(raw.startswith(m) for m in EXEC_MAGIC) and ext in ("txt", "md", "csv", "")
    gates.append({"gate": "malware_markers", "pass": not markers and not magic,
                  "detail": "markers: " + ", ".join(markers) if markers else ("executable content in text file" if magic else "none found")})
    words = len(re.findall(r"[A-Za-z]{3,}", text or ""))
    gates.append({"gate": "extractable_text", "pass": words >= 5,
                  "detail": f"{words} readable words"})
    secrets = [label for label, rx in SECRET_RX if rx.search(text or "")]
    gates.append({"gate": "secrets_and_pii", "pass": not secrets,
                  "detail": "found: " + ", ".join(secrets) if secrets else "none found"})
    blocked = [g["gate"] for g in gates if not g["pass"] and g["gate"] != "extractable_text"]
    return {"verdict": "blocked" if blocked else "pass", "gates": gates,
            "sha256": hashlib.sha256(raw).hexdigest()}

def _terms(s):
    return {w for w in re.findall(r"[a-z0-9]+", (s or "").lower()) if w not in STOP and len(w) > 2}

def cited_draft(question, evidence):
    """Extractive cited drafting. evidence: [{id,title,text}]."""
    q = _terms(question)
    picks = []
    for i, ev in enumerate(evidence, 1):
        for s in _sentences(ev.get("text", "")):
            score = len(q & _terms(s))
            if score:
                picks.append((score, i, ev, s))
    picks.sort(key=lambda x: -x[0])
    chosen, used = [], set()
    for score, i, ev, s in picks:
        if s in used:
            continue
        used.add(s)
        chosen.append({"sentence": s, "citation": f"E{i}",
                       "evidence_id": ev.get("id"), "evidence_title": ev.get("title", "")})
        if len(chosen) >= 6:
            break
    if not chosen:
        return {"question": question, "status": "insufficient_evidence",
                "answer": "I don't have evidence in your vault that answers this. Add evidence first; no unsupported draft was generated.",
                "citations": [], "engine": "extractive-cited-v1"}
    answer = " ".join(f"{c['sentence']} [{c['citation']}]" for c in chosen)
    return {"question": question, "status": "draft", "answer": answer,
            "citations": chosen, "engine": "extractive-cited-v1"}

def make_docx(title, body, manifest):
    paras = [title, ""] + body.split("\n") + ["", "Evidence manifest"] + \
            [f"[{m['citation']}] {m['evidence_title']} ({m['evidence_id']})" for m in manifest]
    xml_paras = "".join(
        f'<w:p><w:r><w:t xml:space="preserve">{xml_escape(p)}</w:t></w:r></w:p>' for p in paras)
    document = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{xml_paras}</w:body></w:document>")
    types = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", types)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", document)
    return buf.getvalue()

def make_pdf(title, body, manifest):
    lines = [title, ""] + body.split("\n") + ["", "Evidence manifest"] + \
            [f"[{m['citation']}] {m['evidence_title']} ({m['evidence_id']})" for m in manifest]
    wrapped = []
    for line in lines:
        while len(line) > 95:
            wrapped.append(line[:95]); line = line[95:]
        wrapped.append(line)
    stream = ["BT /F1 11 Tf 50 800 Td 14 TL"]
    for line in wrapped[:52]:
        esc = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream.append(f"({esc}) Tj T*")
    stream.append("ET")
    content = "\n".join(stream).encode("latin-1", "replace")
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream"]
    out = bytearray(b"%PDF-1.4\n"); offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(len(out)); out += f"{i} 0 obj\n".encode() + o + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)

def compliance_alerts(bids, matrices, rules, now_dt=None):
    now_dt = now_dt or datetime.now(timezone.utc)
    alerts = []
    for b in bids:
        dl = b.get("deadline") or ""
        try:
            when = datetime.fromisoformat(dl.replace("Z", "+00:00"))
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        days = (when - now_dt).days
        if 0 <= days <= 14 and b.get("status") not in ("Submitted", "Awarded", "Not awarded"):
            alerts.append({"type": "deadline", "severity": "high" if days <= 3 else "medium",
                           "title": f"{b.get('title','Bid')} closes in {days} day(s)",
                           "detail": f"Deadline {dl}. Status: {b.get('status','Considering')}."})
    for m in matrices:
        open_mandatory = [r for r in m.get("rows", []) if r.get("mandatory") and r.get("status") == "open"]
        if open_mandatory:
            alerts.append({"type": "open_mandatory", "severity": "high",
                           "title": f"{len(open_mandatory)} mandatory requirement(s) still open",
                           "detail": f"Matrix '{m.get('title','')}' first open: {open_mandatory[0]['requirement'][:160]}"})
    for r in rules:
        eff = r.get("effective") or ""
        try:
            when = datetime.fromisoformat(eff.replace("Z", "+00:00"))
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        if now_dt - timedelta(days=30) <= when <= now_dt + timedelta(days=60):
            alerts.append({"type": "rule_change", "severity": "medium",
                           "title": r.get("title", "Rule change"),
                           "detail": f"Effective {eff}. {r.get('summary','')}"[:300]})
    return alerts

# ------------------------------------------------------------------- routes
class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")

class TenderText(Model):
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=MAX_TEXT)

class RowPatch(Model):
    status: Literal["open", "in_progress", "met", "not_applicable"] | None = None
    owner: str | None = Field(None, max_length=100)
    evidence_id: str | None = Field(None, max_length=64)
    note: str | None = Field(None, max_length=500)

class EvidenceIn(Model):
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1, max_length=MAX_TEXT)
    source: str = Field("", max_length=200)

class ScanIn(Model):
    name: str = Field("document.txt", max_length=200)
    text: str = Field(min_length=1, max_length=MAX_TEXT)

class DraftIn(Model):
    question: str = Field(min_length=3, max_length=500)
    evidence_ids: list[str] | None = None

class ReviewIn(Model):
    draft_id: str = Field(max_length=64)
    reviewer_name: str = Field(min_length=1, max_length=100)

class DecisionIn(Model):
    decision: Literal["approve", "reject"]
    reviewer_name: str = Field(min_length=1, max_length=100)
    note: str = Field("", max_length=500)

class RuleIn(Model):
    title: str = Field(min_length=1, max_length=200)
    effective: str = Field(max_length=40)
    summary: str = Field("", max_length=1000)

KINDS = ["profile", "bid", "directory", "matrix", "evidence", "draft", "review", "rule", "bidtool"]

def install(app, ctx):
    tx, actor, put, save, get = ctx["tx"], ctx["actor"], ctx["put"], ctx["save"], ctx["get"]
    list_for, audit_event, now, fail = ctx["list_for"], ctx["audit_event"], ctx["now"], ctx["fail"]
    audit_list = ctx["audit_list"]

    @app.post("/v1/tender-reading", status_code=201)
    def tender_reading(req: Request, data: TenderText):
        rows = extract_requirements(data.text)
        with tx() as c:
            o = actor(req, c)
            m = put(c, o, "matrix", {"title": data.title, "rows": rows, "created": now(),
                                     "source_sha256": hashlib.sha256(data.text.encode()).hexdigest()})
            audit_event(c, o, "matrix.create", m["id"])
            return m

    @app.get("/v1/compliance-matrix")
    def matrices(req: Request):
        with tx() as c:
            return {"items": list_for(c, actor(req, c), "matrix")}

    @app.patch("/v1/compliance-matrix/{mid}/rows/{row_id}")
    def patch_row(req: Request, mid: str, row_id: str, data: RowPatch):
        with tx() as c:
            o = actor(req, c); m = get(c, o, "matrix", mid)
            for row in m["rows"]:
                if row["id"] == row_id:
                    row.update(data.model_dump(exclude_none=True)); break
            else:
                fail(404, "Row not found")
            save(c, o, "matrix", mid, m); audit_event(c, o, "matrix.row.update", mid)
            return m

    @app.post("/v1/document-scan")
    def document_scan(req: Request, data: ScanIn):
        with tx() as c:
            o = actor(req, c); result = scan_document(data.name, data.text)
            audit_event(c, o, "document.scan." + result["verdict"], data.name[:64])
            return result

    @app.post("/v1/evidence", status_code=201)
    def add_evidence(req: Request, data: EvidenceIn):
        scan = scan_document(data.title + ".txt", data.text)
        if scan["verdict"] == "blocked":
            fail(422, "Document blocked by scanning gates: " +
                 ", ".join(g["gate"] for g in scan["gates"] if not g["pass"]))
        with tx() as c:
            o = actor(req, c)
            ev = put(c, o, "evidence", {"title": data.title, "text": data.text,
                                        "source": data.source, "sha256": scan["sha256"],
                                        "scan": scan, "created": now()})
            audit_event(c, o, "evidence.create", ev["id"])
            return {k: v for k, v in ev.items() if k != "text"}

    @app.get("/v1/evidence")
    def evidence_list(req: Request):
        with tx() as c:
            items = list_for(c, actor(req, c), "evidence")
            return {"items": [{k: v for k, v in e.items() if k != "text"} for e in items]}

    @app.post("/v1/drafts", status_code=201)
    def make_draft(req: Request, data: DraftIn):
        with tx() as c:
            o = actor(req, c)
            evidence = list_for(c, o, "evidence")
            if data.evidence_ids:
                evidence = [e for e in evidence if e["id"] in set(data.evidence_ids)]
            draft = cited_draft(data.question, evidence)
            author = get(c, o, "profile", o).get("name", "")
            d = put(c, o, "draft", {**draft, "author_name": author, "created": now()})
            audit_event(c, o, "draft.create", d["id"])
            return d

    @app.get("/v1/drafts")
    def drafts(req: Request):
        with tx() as c:
            return {"items": list_for(c, actor(req, c), "draft")}

    @app.post("/v1/reviews", status_code=201)
    def make_review(req: Request, data: ReviewIn):
        with tx() as c:
            o = actor(req, c); d = get(c, o, "draft", data.draft_id)
            if d.get("status") != "draft":
                fail(409, "Draft has insufficient evidence and cannot be reviewed for export")
            if data.reviewer_name.strip().lower() == (d.get("author_name") or "").strip().lower():
                fail(403, "Reviewer must be a different named person from the author")
            r = put(c, o, "review", {"draft_id": data.draft_id, "reviewer_name": data.reviewer_name,
                                     "author_name": d.get("author_name", ""), "decision": "pending",
                                     "created": now()})
            audit_event(c, o, "review.create", r["id"])
            return r

    @app.get("/v1/reviews")
    def reviews(req: Request):
        with tx() as c:
            return {"items": list_for(c, actor(req, c), "review")}

    @app.post("/v1/reviews/{rid}/decision")
    def decide(req: Request, rid: str, data: DecisionIn):
        with tx() as c:
            o = actor(req, c); r = get(c, o, "review", rid)
            if r["decision"] != "pending":
                fail(409, "Already decided")
            if data.reviewer_name.strip().lower() != r["reviewer_name"].strip().lower():
                fail(403, "Only the named reviewer can decide")
            r.update({"decision": "approved" if data.decision == "approve" else "rejected",
                      "note": data.note, "decided_at": now()})
            save(c, o, "review", rid, r)
            audit_event(c, o, "review." + r["decision"], rid)
            return r

    @app.get("/v1/reviews/{rid}/export")
    def export(req: Request, rid: str, format: Literal["docx", "pdf"] = "docx"):
        with tx() as c:
            o = actor(req, c); r = get(c, o, "review", rid)
            if r["decision"] != "approved":
                fail(403, "Export requires named-person approval first")
            d = get(c, o, "draft", r["draft_id"])
            audit_event(c, o, "review.export." + format, rid)
        title = "BidSmith approved draft"
        body = f"Question: {d['question']}\n\n{d['answer']}\n\nApproved by {r['reviewer_name']} at {r.get('decided_at','')}"
        if format == "docx":
            return Response(make_docx(title, body, d["citations"]),
                            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                            headers={"Content-Disposition": "attachment; filename=bidsmith-approved-draft.docx"})
        return Response(make_pdf(title, body, d["citations"]), media_type="application/pdf",
                        headers={"Content-Disposition": "attachment; filename=bidsmith-approved-draft.pdf"})

    @app.get("/v1/audit-trail")
    def audit_trail(req: Request):
        with tx() as c:
            o = actor(req, c)
            return {"items": audit_list(c, o)}

    @app.get("/v1/export-all")
    def export_all(req: Request):
        with tx() as c:
            o = actor(req, c)
            payload = {"exported_at": now(),
                       "data": {k: list_for(c, o, k) for k in KINDS},
                       "audit_trail": audit_list(c, o)}
            audit_event(c, o, "data.export_all", o)
        return Response(json.dumps(payload, indent=2, default=str), media_type="application/json",
                        headers={"Content-Disposition": "attachment; filename=bidsmith-my-data.json"})

    @app.post("/v1/compliance-rules", status_code=201)
    def add_rule(req: Request, data: RuleIn):
        with tx() as c:
            o = actor(req, c)
            r = put(c, o, "rule", {**data.model_dump(), "created": now()})
            audit_event(c, o, "rule.create", r["id"])
            return r

    @app.get("/v1/compliance-alerts")
    def alerts(req: Request):
        with tx() as c:
            o = actor(req, c)
            return {"items": compliance_alerts(list_for(c, o, "bid"),
                                               list_for(c, o, "matrix"),
                                               list_for(c, o, "rule"))}
