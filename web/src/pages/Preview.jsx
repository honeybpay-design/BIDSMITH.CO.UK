import { useEffect, useState } from "react";
import * as api from "../lib/api.js";
import { Container, Eyebrow, StatusPill } from "../components/ui.jsx";
import { Link } from "react-router";

import ReleaseSearch from "./ReleaseSearch.tsx";

const filters = ["All", "Goods", "Services", "Works"];

export default function Preview() {
  const [filter, setFilter] = useState("All");
  const [tenders, setTenders] = useState(null);
  const [isSample, setIsSample] = useState(true);
  const [failed, setFailed] = useState(false);
  const [selectedId, setSelectedId] = useState(null);
  const [decisions, setDecisions] = useState({});

  useEffect(() => {
    let alive = true;
    api.opportunities.list().then(
      (r) => { if (alive) { setTenders(r.items); setIsSample(r.sample); setSelectedId(r.items[0]?.id ?? null); } },
      () => { if (alive) setFailed(true); },
    );
    return () => { alive = false; };
  }, []);

  if (!tenders) {
    return (
      <section><Container className="py-24 text-center text-lg text-muted" role="status">
        {failed ? "We couldn’t load the opportunities. Please refresh the page to try again." : "Loading opportunities…"}
      </Container></section>
    );
  }
  if (!isSample) return <ReleaseSearch />;
  if (tenders.length === 0) {
    return (
      <section><Container className="py-24 text-center text-lg text-muted">No opportunities to show yet.</Container></section>
    );
  }

  const visible = tenders.filter((t) => filter === "All" || t.category === filter);
  const selected = tenders.find((t) => t.id === selectedId) || visible[0] || tenders[0];
  const decision = decisions[selected.id];

  return (
    <>
      <section className="on-dark relative overflow-hidden bg-ink text-onink">
        <img src="/static/stock_london-eye-shard-93e35e-1.jpg" alt="The River Thames running through London towards the Houses of Parliament" className="absolute inset-0 h-full w-full object-cover" />
        <div className="absolute inset-0 bg-ink/55 lg:bg-gradient-to-r lg:from-ink/85 lg:via-ink/30 lg:to-ink/0" />
        <Container className="relative py-20 sm:py-32">
          <div className="rise"><Eyebrow dark>Product preview</Eyebrow></div>
          <h1 className="rise rise-1 mt-5 max-w-3xl text-5xl font-bold sm:text-7xl">A look inside the workspace.</h1>
          <p className="rise rise-2 mt-6 max-w-2xl text-lg leading-relaxed text-onink-muted sm:text-xl">
            Try the opportunity list and a bid / no-bid review. Everything here is fictional sample data, shown to illustrate how BidSmith will work.
          </p>
        </Container>
      </section>

      <section>
        <Container className="py-10 sm:py-14">
          {isSample && (
            <p className="rounded-md border border-amber-ink/30 bg-amber-soft px-4 py-3 text-sm font-medium text-amber-ink">
              Sample data only. These are not real tenders, buyers or evidence.
            </p>
          )}

          <div className="mt-8 grid gap-8 lg:grid-cols-[22rem_1fr]">
            <div>
              <h2 className="font-display text-2xl font-semibold">Opportunities</h2>
              <div role="group" aria-label="Filter by category" className="mt-4 flex flex-wrap gap-2">
                {filters.map((f) => (
                  <button
                    key={f}
                    type="button"
                    aria-pressed={filter === f}
                    onClick={() => {
                      setFilter(f);
                      const first = tenders.find((t) => f === "All" || t.category === f);
                      if (first) setSelectedId(first.id);
                    }}
                    className={`min-h-11 rounded-full border px-4 text-sm font-semibold transition-colors ${
                      filter === f ? "border-ink bg-ink text-onink" : "border-ink/30 bg-card hover:border-ink"
                    }`}
                  >
                    {f}
                  </button>
                ))}
              </div>
              <ul className="mt-5 space-y-3">
                {visible.map((t) => (
                  <li key={t.id}>
                    <button
                      type="button"
                      aria-pressed={selected.id === t.id}
                      onClick={() => setSelectedId(t.id)}
                      className={`w-full rounded-xl border p-4 text-left transition-colors ${
                        selected.id === t.id ? "border-ink bg-card shadow-[0_18px_45px_-18px_rgba(10,10,10,0.35)]" : "border-line bg-card hover:border-ink"
                      }`}
                    >
                      <span className="font-mono text-xs text-muted">{t.id} · {t.category}</span>
                      <span className="mt-1 block font-semibold leading-snug">{t.title}</span>
                      <span className="mt-1 block text-sm text-muted">{t.buyer}</span>
                      <span className="mt-2 block font-mono text-xs text-ember-deep">Closes {t.deadline}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>

            <article className="min-w-0 rounded-xl border border-ink/80 bg-card" aria-live="polite">
              <header className="border-b border-line p-5 sm:p-7">
                <p className="font-mono text-xs text-muted">{selected.id} · CPV {selected.cpv} · {selected.value}</p>
                <h2 className="mt-2 text-2xl font-semibold leading-tight sm:text-3xl">{selected.title}</h2>
                <p className="mt-1 text-muted">{selected.buyer} · {selected.regime}</p>
                <p className="mt-3 font-mono text-sm text-ember-deep">Deadline: {selected.deadline}</p>
              </header>

              <div className="border-b border-line p-5 sm:p-7">
                <h3 className="text-xl font-semibold">Bid / no-bid assessment</h3>
                <ul className="mt-4 divide-y divide-line">
                  {selected.checks.map(([k, s, note]) => (
                    <li key={k} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 py-3">
                      <div>
                        <p className="font-semibold">{k}</p>
                        <p className="text-sm text-muted">{note}</p>
                      </div>
                      <StatusPill status={s} />
                    </li>
                  ))}
                </ul>
                <div className="mt-5 flex flex-col gap-3 sm:flex-row sm:items-center">
                  <button
                    type="button"
                    onClick={() => setDecisions((d) => ({ ...d, [selected.id]: "bid" }))}
                    className="min-h-11 rounded-md bg-ink px-5 font-semibold text-onink hover:bg-ink-2"
                  >
                    Mark as bid
                  </button>
                  <button
                    type="button"
                    onClick={() => setDecisions((d) => ({ ...d, [selected.id]: "no-bid" }))}
                    className="min-h-11 rounded-md border border-ink/40 px-5 font-semibold hover:bg-paper"
                  >
                    Mark as no-bid
                  </button>
                  {decision && (
                    <p role="status" className="font-mono text-sm text-moss">
                      Decision recorded: {decision === "bid" ? "Bid" : "No-bid"} (sample)
                    </p>
                  )}
                </div>
              </div>

              <div className="p-5 sm:p-7">
                <h3 className="text-xl font-semibold">Compliance matrix</h3>
                <div className="mt-4 overflow-x-auto">
                  <table className="w-full min-w-[34rem] text-left text-[0.95rem]">
                    <caption className="sr-only">Requirements, evidence and status for {selected.title}</caption>
                    <thead>
                      <tr className="border-b border-ink font-sans text-xs font-semibold uppercase tracking-wider text-muted">
                        <th scope="col" className="py-2 pr-4 font-medium">Requirement</th>
                        <th scope="col" className="py-2 pr-4 font-medium">Mandatory</th>
                        <th scope="col" className="py-2 pr-4 font-medium">Evidence</th>
                        <th scope="col" className="py-2 font-medium">Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {selected.reqs.map(([r, m, ev, s]) => (
                        <tr key={r} className="border-b border-line align-top">
                          <th scope="row" className="py-3 pr-4 font-semibold">{r}</th>
                          <td className="py-3 pr-4">{m ? "Yes" : "No"}</td>
                          <td className="py-3 pr-4 font-mono text-xs leading-relaxed text-muted">{ev}</td>
                          <td className="py-3"><StatusPill status={s} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="mt-4 text-sm leading-relaxed text-muted">
                  Where evidence is missing, BidSmith shows “Insufficient evidence” instead of inventing an answer.
                </p>
              </div>
            </article>
          </div>

          <p className="mt-10 text-center text-muted">
            Like what you see? <Link to="/early-access" className="text-link font-semibold text-ember-deep">Join early access</Link>
          </p>
        </Container>
      </section>
    </>
  );
}
