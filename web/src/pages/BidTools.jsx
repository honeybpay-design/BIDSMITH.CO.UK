import { useCallback, useEffect, useState } from "react";
import * as api from "../lib/api.js";

const field = "mt-2 block min-h-12 w-full rounded-md border border-ink/40 bg-white px-3.5 py-2.5 text-base text-ink placeholder:text-muted focus:border-ember";
const btn = "mt-3 inline-flex min-h-11 items-center rounded-md bg-ink px-4 py-2 text-sm font-semibold text-onink disabled:opacity-50";
const card = "rounded-xl border border-line bg-card p-6";

const CRITERIA = [
  ["fit", "Fit — does this match work you actually do?"],
  ["capacity", "Capacity — people and time to deliver and to bid"],
  ["evidence", "Evidence — insurance, certifications, policies ready"],
  ["margin", "Margin — can you price it profitably?"],
  ["relationship", "Relationship — do you know the buyer or incumbent?"],
  ["risk", "Risk — delivery, payment and contract risk (5 = very risky)"],
];

export default function BidTools() {
  const [msg, setMsg] = useState("");
  const [packs, setPacks] = useState([]);
  const [title, setTitle] = useState("");
  const [filename, setFilename] = useState("");
  const [text, setText] = useState("");
  const [newItem, setNewItem] = useState({});
  const [ratings, setRatings] = useState({});
  const [comp, setComp] = useState({});

  const reload = useCallback(async () => {
    try {
      const r = await api.bidTools.list();
      setPacks(r.items || []);
    } catch {
      setMsg("Bid tools could not load just now. Try again in a moment.");
    }
  }, []);
  useEffect(() => { reload(); }, [reload]);

  const run = async (fn, ok) => {
    try { await fn(); setMsg(ok); await reload(); }
    catch (err) { setMsg(err?.body?.detail || "That did not work. Check the details and try again."); }
  };

  const onFile = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!/\.(txt|md|csv|json)$/i.test(file.name)) {
      setMsg("That file type is not read in the browser yet. Open it, copy the text, and paste it below — PDF and Word parsing is not claimed here.");
      return;
    }
    setFilename(file.name);
    if (!title) setTitle(file.name.replace(/\.[^.]+$/, ""));
    setText(await file.text());
    setMsg(`Loaded ${file.name}. Check the text, then save the tender pack.`);
  };

  const patch = (pack, data, ok) => run(() => api.bidTools.patch(pack.id, data), ok);

  return (
    <div className="grid gap-6">
      {msg && <p role="status" className="rounded-md bg-skywash px-4 py-3 font-medium text-ink">{msg}</p>}

      <section className={card} aria-labelledby="bt-upload">
        <h2 id="bt-upload" className="text-xl font-bold">Tender pack upload</h2>
        <p className="mt-2 text-muted">Upload a text file (.txt, .md, .csv, .json) or paste the tender pack text. Dates in the pack become a deadline checklist you can verify against the source line.</p>
        <input className={field} placeholder="Tender title" value={title} onChange={(e) => setTitle(e.target.value)} />
        <label className="mt-3 block text-sm font-semibold">Tender pack file
          <input type="file" accept=".txt,.md,.csv,.json,text/plain" className="mt-2 block w-full text-base" onChange={onFile} />
        </label>
        <textarea className={field} rows={8} placeholder="…or paste the tender pack text here" value={text} onChange={(e) => setText(e.target.value)} />
        <button className={btn} disabled={!title.trim() || !text.trim()}
          onClick={() => run(async () => {
            await api.bidTools.create(title.trim(), filename, text);
            setTitle(""); setFilename(""); setText("");
          }, "Tender pack saved. Deadline checklist created below.")}>
          Save tender pack
        </button>
      </section>

      {packs.length === 0 && (
        <section className={card}><p className="text-muted">No tender packs yet. Save one above and its deadline checklist, bid/no-bid score and competitor notes will live here.</p></section>
      )}

      {packs.map((pack) => {
        const done = (pack.checklist || []).filter((i) => i.done).length;
        const total = (pack.checklist || []).length;
        const packRatings = ratings[pack.id] || pack.score_inputs || {};
        const packComp = comp[pack.id] || { name: "", note: "" };
        return (
          <section key={pack.id} className={card} aria-labelledby={`bt-${pack.id}`}>
            <h2 id={`bt-${pack.id}`} className="text-xl font-bold">{pack.title}</h2>
            <p className="mt-1 text-sm text-muted">
              {pack.filename || "Pasted text"} · {pack.word_count} words · sha256 {String(pack.sha256 || "").slice(0, 12)}…
            </p>

            <h3 className="mt-6 font-bold">Deadline checklist ({done}/{total} done)</h3>
            <ul className="mt-2 grid gap-2">
              {(pack.checklist || []).map((item) => (
                <li key={item.id} className="flex flex-wrap items-start gap-3 rounded-md border border-line p-3">
                  <input type="checkbox" className="mt-1 h-5 w-5" checked={!!item.done}
                    aria-label={item.label}
                    onChange={(e) => patch(pack, {
                      checklist: pack.checklist.map((i) => i.id === item.id ? { ...i, done: e.target.checked } : i),
                    }, "Checklist updated.")} />
                  <span className={`min-w-0 flex-1 ${item.done ? "line-through opacity-60" : ""}`}>
                    {item.label}
                    {item.source && <span className="block text-sm text-muted">From pack: “{item.source}”</span>}
                  </span>
                </li>
              ))}
            </ul>
            <div className="flex flex-wrap gap-2">
              <input className={`${field} flex-1`} placeholder="Add a checklist item"
                value={newItem[pack.id] || ""}
                onChange={(e) => setNewItem({ ...newItem, [pack.id]: e.target.value })} />
              <button className={btn} disabled={!(newItem[pack.id] || "").trim()}
                onClick={() => patch(pack, {
                  checklist: [...(pack.checklist || []),
                    { id: `custom-${Date.now()}`, label: newItem[pack.id].trim(), date: "", done: false, source: "" }],
                }, "Checklist item added.")}>
                Add item
              </button>
            </div>

            <h3 className="mt-6 font-bold">Bid / no-bid score</h3>
            <p className="mt-1 text-muted">Rate each 0–5. The score is a transparent weighted sum of your ratings — risk counts against you.</p>
            <div className="mt-3 grid gap-3">
              {CRITERIA.map(([key, label]) => (
                <label key={key} className="flex flex-wrap items-center gap-3">
                  <span className="min-w-0 flex-1">{label}</span>
                  <input type="range" min="0" max="5" step="1" className="w-40"
                    aria-label={label} value={packRatings[key] ?? 0}
                    onChange={(e) => setRatings({ ...ratings, [pack.id]: { ...packRatings, [key]: Number(e.target.value) } })} />
                  <strong className="w-8">{packRatings[key] ?? 0}/5</strong>
                </label>
              ))}
            </div>
            <button className={btn}
              onClick={() => patch(pack, { score_inputs: packRatings }, "Bid/no-bid score saved.")}>
              Save score
            </button>
            {pack.score && (
              <p className="mt-3 rounded-md border border-line p-3">
                <strong>{pack.score.score}/100 — {pack.score.verdict}</strong>
                <span className="block text-sm text-muted">{pack.score.method}</span>
              </p>
            )}

            <h3 className="mt-6 font-bold">Competitor notes</h3>
            <ul className="mt-2 grid gap-2">
              {(pack.competitors || []).map((c, i) => (
                <li key={i} className="rounded-md border border-line p-3">
                  <strong>{c.name}</strong>{c.note ? <span className="text-muted"> — {c.note}</span> : null}
                </li>
              ))}
              {(pack.competitors || []).length === 0 && <li className="text-muted">No competitors recorded yet.</li>}
            </ul>
            <input className={field} placeholder="Competitor name" value={packComp.name}
              onChange={(e) => setComp({ ...comp, [pack.id]: { ...packComp, name: e.target.value } })} />
            <input className={field} placeholder="Note — strengths, incumbent, likely price" value={packComp.note}
              onChange={(e) => setComp({ ...comp, [pack.id]: { ...packComp, note: e.target.value } })} />
            <button className={btn} disabled={!packComp.name.trim()}
              onClick={() => patch(pack, {
                competitors: [...(pack.competitors || []), { name: packComp.name.trim(), note: packComp.note.trim() }],
              }, "Competitor note saved.")}>
              Add competitor
            </button>

            <h3 className="mt-6 font-bold">Export</h3>
            <p className="mt-1 text-muted">Download this pack with its checklist, score and competitor notes.</p>
            <div className="flex flex-wrap gap-3">
              <a className={btn} href={`/v1/bid-tools/${pack.id}/export?format=md`}>Export Markdown</a>
              <a className={btn} href={`/v1/bid-tools/${pack.id}/export?format=json`}>Export JSON</a>
            </div>
          </section>
        );
      })}
    </div>
  );
}
