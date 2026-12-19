import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.bid_tools import (
    bid_score, default_checklist, export_markdown, extract_deadlines,
)

PACK = """Invitation to tender: cleaning services
Clarification questions by 10 January 2027.
Submission deadline: 31 January 2027 at 12:00.
Contract starts 01/04/2027.
Invalid date 45 January 2027 must be ignored.
"""


def test_extract_deadlines_formats_and_labels():
    found = extract_deadlines(PACK)
    dates = [d["date"] for d in found]
    assert dates == ["2027-01-10", "2027-01-31", "2027-04-01"]
    deadline = [d for d in found if d["date"] == "2027-01-31"][0]
    assert deadline["label"] == "deadline"
    assert "Submission deadline" in deadline["source"]


def test_default_checklist_includes_deadlines_and_standard_steps():
    items = default_checklist(extract_deadlines(PACK))
    assert any("2027-01-31" in i["label"] for i in items)
    assert any("Named-person review" in i["label"] for i in items)
    assert all(i["done"] is False for i in items)


def test_bid_score_verdicts_and_risk_inversion():
    strong = bid_score({"fit": 5, "capacity": 5, "evidence": 5,
                        "margin": 5, "relationship": 5, "risk": 0})
    assert strong["score"] == 100 and strong["verdict"] == "Bid"
    weak = bid_score({"fit": 0, "capacity": 0, "evidence": 0,
                      "margin": 0, "relationship": 0, "risk": 5})
    assert weak["score"] == 0 and weak["verdict"] == "No-bid"
    mid = bid_score({"fit": 3, "capacity": 3, "evidence": 3,
                     "margin": 3, "relationship": 3, "risk": 3})
    assert 45 <= mid["score"] < 65 and mid["verdict"] == "Bid with caution"


def test_export_markdown_contains_all_sections():
    rec = {"title": "Cleaning", "filename": "pack.txt", "sha256": "abc",
           "word_count": 10, "text": PACK,
           "checklist": default_checklist(extract_deadlines(PACK)),
           "score": bid_score({"fit": 5, "risk": 0}),
           "competitors": [{"name": "Incumbent Ltd", "note": "holds contract"}]}
    md = export_markdown(rec)
    for needle in ["Deadline checklist", "Bid / no-bid", "Competitor notes",
                   "Incumbent Ltd", "2027-01-31", "Tender pack text"]:
        assert needle in md
