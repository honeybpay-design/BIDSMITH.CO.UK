"""Bid tools: tender pack intake, deadline checklist, bid/no-bid score,
competitor notes and export, on the existing bs_records store (kind
"bidtool", one record per tender pack).

Honesty notes:
- File upload is text extracted in the browser (.txt/.md/.csv/.json or
  pasted text). Binary formats (PDF/Word) are not parsed server-side yet;
  the UI says so and asks for pasted text instead of pretending.
- Deadline extraction is deterministic date-pattern matching on the pack
  text, labelled with the surrounding line so a human can verify it.
- The bid/no-bid score is a transparent weighted sum of the user's own
  0-5 ratings; the weights and thresholds are returned with the result.
"""
import hashlib, json, re
from datetime import datetime, timezone

from fastapi import Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field
from typing import Literal

MAX_TEXT = 200_000
KIND = "bidtool"

MONTHS = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"])}
MONTHS.update({m[:3]: n for m, n in list(MONTHS.items())})

DATE_PATTERNS = [
    # 31 January 2027 / 31 Jan 2027
    (re.compile(r"\b(\d{1,2})\s+([A-Za-z]{3,9})\s+(\d{4})\b"), "dmy_name"),
    # January 31, 2027
    (re.compile(r"\b([A-Za-z]{3,9})\s+(\d{1,2}),?\s+(\d{4})\b"), "mdy_name"),
    # 2027-01-31
    (re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"), "iso"),
    # 31/01/2027 (UK day-first)
    (re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b"), "dmy_slash"),
]
DEADLINE_WORDS = ("deadline", "closing", "close", "submit", "submission",
                  "return by", "due", "clarification", "questions by",
                  "tender return", "receipt of tenders")


def _valid(y, m, d):
    try:
        return datetime(int(y), int(m), int(d), tzinfo=timezone.utc).date().isoformat()
    except (ValueError, TypeError):
        return None


def extract_deadlines(text):
    """Return [{date, label, source}] de-duplicated, earliest first."""
    found = {}
    for line in (text or "").splitlines():
        low = line.lower()
        for pat, kind in DATE_PATTERNS:
            for match in pat.finditer(line):
                g = match.groups()
                if kind == "dmy_name":
                    iso = _valid(g[2], MONTHS.get(g[1].lower(), 0), g[0])
                elif kind == "mdy_name":
                    iso = _valid(g[2], MONTHS.get(g[0].lower(), 0), g[1])
                elif kind == "iso":
                    iso = _valid(g[0], g[1], g[2])
                else:
                    iso = _valid(g[2], g[1], g[0])
                if not iso:
                    continue
                label = next((w for w in DEADLINE_WORDS if w in low), "date in pack")
                key = (iso, label)
                if key not in found:
                    found[key] = {"date": iso, "label": label,
                                  "source": line.strip()[:200]}
    return sorted(found.values(), key=lambda x: x["date"])


def default_checklist(deadlines):
    items = [{"id": f"d{i+1}", "label": f"{d['label'].title()} — {d['date']}",
              "date": d["date"], "done": False, "source": d["source"]}
             for i, d in enumerate(deadlines)]
    items += [
        {"id": "std-read", "label": "Read the full tender pack and note mandatory requirements", "date": "", "done": False, "source": ""},
        {"id": "std-evidence", "label": "Gather evidence (insurance, certifications, policies)", "date": "", "done": False, "source": ""},
        {"id": "std-price", "label": "Price the work and check margin", "date": "", "done": False, "source": ""},
        {"id": "std-review", "label": "Named-person review before submission", "date": "", "done": False, "source": ""},
        {"id": "std-submit", "label": "Submit before the closing deadline and keep the receipt", "date": "", "done": False, "source": ""},
    ]
    return items


# Weights sum to 100. Risk is inverted (5 = very risky scores 0).
SCORE_WEIGHTS = {"fit": 30, "capacity": 20, "evidence": 20,
                 "margin": 15, "relationship": 15, "risk": 20}


def bid_score(inputs):
    """inputs: dict of 0-5 ratings. Returns transparent weighted score."""
    total_w = sum(SCORE_WEIGHTS.values())
    parts, score = {}, 0.0
    for key, weight in SCORE_WEIGHTS.items():
        raw = max(0, min(5, float((inputs or {}).get(key, 0) or 0)))
        effective = (5 - raw) if key == "risk" else raw
        points = weight * effective / 5
        parts[key] = {"rating": raw, "weight": weight, "points": round(points, 1)}
        score += points
    pct = round(100 * score / total_w)
    verdict = ("Bid" if pct >= 65 else
               "Bid with caution" if pct >= 45 else "No-bid")
    return {"score": pct, "verdict": verdict, "parts": parts,
            "method": "Weighted sum of your 0-5 ratings (risk inverted); "
                      "65+ Bid, 45-64 Bid with caution, under 45 No-bid."}


def export_markdown(rec):
    lines = [f"# Bid tools — {rec.get('title', 'Tender pack')}", "",
             f"Source file: {rec.get('filename') or 'pasted text'}",
             f"Pack sha256: {rec.get('sha256', '')}",
             f"Words: {rec.get('word_count', 0)}", "",
             "## Deadline checklist"]
    for item in rec.get("checklist", []):
        mark = "x" if item.get("done") else " "
        when = f" ({item['date']})" if item.get("date") else ""
        lines.append(f"- [{mark}] {item.get('label', '')}{when}")
    score = rec.get("score")
    lines += ["", "## Bid / no-bid"]
    if score:
        lines.append(f"Score: {score['score']}/100 — {score['verdict']}")
        for key, part in score.get("parts", {}).items():
            lines.append(f"- {key}: {part['rating']}/5 (weight {part['weight']}, {part['points']} points)")
        lines.append(f"Method: {score.get('method', '')}")
    else:
        lines.append("Not scored yet.")
    lines += ["", "## Competitor notes"]
    notes = rec.get("competitors", [])
    lines += [f"- {n.get('name', '')}: {n.get('note', '')}" for n in notes] or ["- None recorded."]
    lines += ["", "## Tender pack text", "", rec.get("text", "")]
    return "\n".join(lines) + "\n"


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PackIn(Model):
    title: str = Field(min_length=1, max_length=200)
    filename: str = Field("", max_length=200)
    text: str = Field(min_length=1, max_length=MAX_TEXT)


class ChecklistItem(Model):
    id: str = Field(max_length=64)
    label: str = Field(min_length=1, max_length=300)
    date: str = Field("", max_length=40)
    done: bool = False
    source: str = Field("", max_length=200)


class Competitor(Model):
    name: str = Field(min_length=1, max_length=200)
    note: str = Field("", max_length=1000)


class PackPatch(Model):
    title: str | None = Field(None, min_length=1, max_length=200)
    checklist: list[ChecklistItem] | None = Field(None, max_length=200)
    score_inputs: dict[str, float] | None = None
    competitors: list[Competitor] | None = Field(None, max_length=100)


def _public(rec):
    return {k: v for k, v in rec.items() if k != "text"} | {
        "text_preview": (rec.get("text") or "")[:500]}


def install(app, ctx):
    tx, actor, put, save, get = ctx["tx"], ctx["actor"], ctx["put"], ctx["save"], ctx["get"]
    list_for, audit_event, now = ctx["list_for"], ctx["audit_event"], ctx["now"]

    @app.post("/v1/bid-tools", status_code=201)
    def create_pack(req: Request, data: PackIn):
        deadlines = extract_deadlines(data.text)
        with tx() as c:
            o = actor(req, c)
            rec = put(c, o, KIND, {
                "title": data.title, "filename": data.filename,
                "text": data.text,
                "sha256": hashlib.sha256(data.text.encode()).hexdigest(),
                "word_count": len(data.text.split()),
                "deadlines": deadlines,
                "checklist": default_checklist(deadlines),
                "score_inputs": {}, "score": None, "competitors": [],
                "created": now()})
            audit_event(c, o, "bidtool.create", rec["id"])
            return _public(rec)

    @app.get("/v1/bid-tools")
    def list_packs(req: Request):
        with tx() as c:
            return {"items": [_public(r) for r in list_for(c, actor(req, c), KIND)]}

    @app.patch("/v1/bid-tools/{pid}")
    def patch_pack(req: Request, pid: str, data: PackPatch):
        with tx() as c:
            o = actor(req, c)
            rec = get(c, o, KIND, pid)
            if data.title is not None:
                rec["title"] = data.title
            if data.checklist is not None:
                rec["checklist"] = [i.model_dump() for i in data.checklist]
            if data.competitors is not None:
                rec["competitors"] = [i.model_dump() for i in data.competitors]
            if data.score_inputs is not None:
                rec["score_inputs"] = data.score_inputs
                rec["score"] = bid_score(data.score_inputs)
            rec["updated"] = now()
            save(c, o, KIND, pid, rec)
            audit_event(c, o, "bidtool.update", pid)
            return _public(rec)

    @app.get("/v1/bid-tools/{pid}/export")
    def export_pack(req: Request, pid: str,
                    format: Literal["md", "json"] = "md"):
        with tx() as c:
            o = actor(req, c)
            rec = get(c, o, KIND, pid)
            audit_event(c, o, "bidtool.export." + format, pid)
        safe = re.sub(r"[^A-Za-z0-9_-]+", "-", rec.get("title", "bid-tools")).strip("-") or "bid-tools"
        if format == "json":
            return Response(json.dumps(rec, indent=2, default=str),
                            media_type="application/json",
                            headers={"Content-Disposition":
                                     f"attachment; filename={safe}.json"})
        return Response(export_markdown(rec), media_type="text/markdown",
                        headers={"Content-Disposition":
                                 f"attachment; filename={safe}.md"})
