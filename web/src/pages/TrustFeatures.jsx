import { useCallback, useEffect, useState } from "react";
import * as api from "../lib/api.js";

const field = "mt-2 block min-h-12 w-full rounded-md border border-ink/40 bg-white px-3.5 py-2.5 text-base text-ink placeholder:text-muted focus:border-ember";
const btn = "mt-3 inline-flex min-h-11 items-center rounded-md bg-ink px-4 py-2 text-sm font-semibold text-onink disabled:opacity-50";
const card = "rounded-xl border border-line bg-card p-6";

export default function TrustFeatures() {
  const [msg, setMsg] = useState("");
  const [matrices, setMatrices] = useState([]);
  const [evidence, setEvidence] = useState([]);
  const [drafts, setDrafts] = useState([]);
  const [reviews, setReviews] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [trail, setTrail] = useState([]);
  const [tenderTitle, setTenderTitle] = useState("");
  const [tenderText, setTenderText] = useState("");
  const [evTitle, setEvTitle] = useState("");
  const [evText, setEvText] = useState("");
  const [question, setQuestion] = useState("");
  const [reviewer, setReviewer] = useState("");

  const reload = useCallback(async () => {
    // allSettled, not all: one failing endpoint (e.g. audit trail before
    // migration 005) must not blank every other tool or hide records that
    // were just created successfully.
    const [m, e, d, r, a, t] = await Promise.allSettled([
      api.trust.matrices(), api.trust.evidence(), api.trust.drafts(),
      api.trust.reviews(), api.trust.alerts(), api.trust.auditTrail(),
    ]);
    const items = (x) => (x.status === "fulfilled" ? x.value.items || [] : null);
    if (items(m)) setMatrices(items(m));
    if (items(e)) setEvidence(items(e));
    if (items(d)) setDrafts(items(d));
    if (items(r)) setReviews(items(r));
    if (items(a)) setAlerts(items(a));
    if (items(t)) setTrail(items(t));
    if ([m, e, d, r, a, t].some((x) => x.status === "rejected")) {
      setMsg("Some tools could not load just now. The rest are up to date; try again in a moment.");
    }
  }, []);
  useEffect(() => { reload(); }, [reload]);

  const run = async (fn, ok) => {
    try { await fn(); setMsg(ok); await reload(); }
    catch (err) { setMsg(err?.body?.detail || "That did not work. Check the details and try again."); }
  };

  return (
    <div className="grid gap-6">
      {msg && <p role="status" className="rounded-md bg-skywash px-4 py-3 font-medium text-ink">{msg}</p>}

      <section className={card} aria-labelledby="tf-alerts">
        <h2 id="tf-alerts" className="text-xl font-bold">Compliance tracker alerts</h2>
        {alerts.length === 0
          ? <p className="mt-2 text-muted">No alerts right now. Deadlines within 14 days, open mandatory requirements and rule changes appear here.</p>
          : <ul className="mt-3 grid gap-2">{alerts.map((a, i) => (
              <li key={i} className="rounded-md border border-line p-3">
                <strong>{a.title}</strong> <span className="text-muted">({a.severity})</span>
                <p className="text-muted">{a.detail}</p>
              </li>))}</ul>}
      </section>

      <section className={card} aria-labelledby="tf-tender">
        <h2 id="tf-tender" className="text-xl font-bold">Tender reading and compliance matrix</h2>
        <p className="mt-2 text-muted">Paste tender text. Requirements, deadlines, evidence and scoring rules become matrix rows you can mark met.</p>
        <input className={field} placeholder="Tender title" value={tenderTitle} onChange={(e) => setTenderTitle(e.target.value)} />
        <textarea className={field} rows={6} placeholder="Paste the tender text here" value={tenderText} onChange={(e) => setTenderText(e.target.value)} />
        <button className={btn} onClick={() => run(() => api.trust.readTender(tenderTitle, tenderText), "Compliance matrix created.")}>Read tender</button>
        {matrices.map((m) => (
          <div key={m.id} className="mt-5">
            <h3 className="font-bold">{m.title}</h3>
            <ul className="mt-2 grid gap-2">
              {(m.rows || []).map((row) => (
                <li key={row.id} className="flex flex-wrap items-center gap-3 rounded-md border border-line p-3">
                  <span className="min-w-0 flex-1">{row.requirement}
                    <span className="block text-sm text-muted">{row.categories.join(", ")}{row.mandatory ? " · mandatory" : ""}</span></span>
                  <select aria-label={`Status for ${row.id}`} value={row.status}
                    onChange={(e) => run(() => api.trust.patchRow(m.id, row.id, { status: e.target.value }), "Row updated.")}>
                    <option value="open">Open</option><option value="in_progress">In progress</option>
                    <option value="met">Met</option><option value="not_applicable">Not applicable</option>
                  </select>
                </li>))}
            </ul>
          </div>))}
      </section>

      <section className={card} aria-labelledby="tf-evidence">
        <h2 id="tf-evidence" className="text-xl font-bold">Evidence vault and document scanning gates</h2>
        <p className="mt-2 text-muted">Evidence is scanned before it is stored: type and size, malware markers, readable text, and secrets or personal-data patterns. Blocked documents are not saved.</p>
        <input className={field} placeholder="Evidence title" value={evTitle} onChange={(e) => setEvTitle(e.target.value)} />
        <textarea className={field} rows={5} placeholder="Paste evidence text" value={evText} onChange={(e) => setEvText(e.target.value)} />
        <button className={btn} onClick={() => run(() => api.trust.addEvidence(evTitle, evText), "Evidence scanned and stored in your vault.")}>Scan and store evidence</button>
        <ul className="mt-4 grid gap-2">
          {evidence.map((e) => <li key={e.id} className="rounded-md border border-line p-3">
            <strong>{e.title}</strong> <span className="text-muted">scan: {e.scan?.verdict} · sha256 {String(e.sha256 || "").slice(0, 12)}…</span></li>)}
        </ul>
      </section>

      <section className={card} aria-labelledby="tf-draft">
        <h2 id="tf-draft" className="text-xl font-bold">Cited drafting, review and export</h2>
        <p className="mt-2 text-muted">Drafts use only sentences from your evidence, each with a citation. If evidence is missing, the draft says so instead of guessing. A different named person must approve before Word or PDF export.</p>
        <input className={field} placeholder="Question to answer from your evidence" value={question} onChange={(e) => setQuestion(e.target.value)} />
        <button className={btn} onClick={() => run(() => api.trust.makeDraft(question), "Draft created.")}>Create cited draft</button>
        <input className={field} placeholder="Named reviewer (not the author)" value={reviewer} onChange={(e) => setReviewer(e.target.value)} />
        <ul className="mt-4 grid gap-3">
          {drafts.map((d) => (
            <li key={d.id} className="rounded-md border border-line p-3">
              <strong>{d.question}</strong>
              <p className="mt-1">{d.answer}</p>
              <p className="text-sm text-muted">Status: {d.status} · engine: {d.engine}</p>
              {d.status === "draft" && (
                <button className={btn} onClick={() => run(() => api.trust.makeReview(d.id, reviewer), "Sent for named-person review.")}>Send to reviewer</button>)}
            </li>))}
        </ul>
        <ul className="mt-4 grid gap-3">
          {reviews.map((r) => (
            <li key={r.id} className="rounded-md border border-line p-3">
              Review by <strong>{r.reviewer_name}</strong> — {r.decision}
              {r.decision === "pending" && (<>
                <button className={btn} onClick={() => run(() => api.trust.decide(r.id, "approve", r.reviewer_name), "Approved.")}>Approve as {r.reviewer_name}</button>
                <button className={btn} onClick={() => run(() => api.trust.decide(r.id, "reject", r.reviewer_name), "Rejected.")}>Reject</button>
              </>)}
              {r.decision === "approved" && (<>
                <a className={btn} href={`/v1/reviews/${r.id}/export?format=docx`}>Download Word</a>
                <a className={btn} href={`/v1/reviews/${r.id}/export?format=pdf`}>Download PDF</a>
              </>)}
            </li>))}
        </ul>
      </section>

      <section className={card} aria-labelledby="tf-data">
        <h2 id="tf-data" className="text-xl font-bold">Download all your data</h2>
        <p className="mt-2 text-muted">One JSON file with your profile, bids, team, matrices, evidence, drafts, reviews, rules and audit trail.</p>
        <a className={btn} href="/v1/export-all">Download my data (JSON)</a>
      </section>

      <section className={card} aria-labelledby="tf-audit">
        <h2 id="tf-audit" className="text-xl font-bold">Audit trail</h2>
        {trail.length === 0 ? <p className="mt-2 text-muted">No recorded actions yet.</p>
          : <ul className="mt-3 grid gap-1">{[...trail].reverse().slice(0, 50).map((t, i) => (
              <li key={i} className="text-sm"><span className="text-muted">{t.created}</span> — {t.action} · {t.target}</li>))}</ul>}
      </section>
    </div>
  );
}
