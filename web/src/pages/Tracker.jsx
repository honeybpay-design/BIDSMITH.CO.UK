import { Container, Eyebrow, PageHero, ButtonLink, StatusPill } from "../components/ui.jsx";
import ArrowRight from "icon:arrow-right";

const sources = ["legislation.gov.uk", "GOV.UK", "Cabinet Office", "Procurement Pathway"];
const covered = [
  "Procurement Act 2023",
  "Procurement Regulations 2024",
  "Procurement Policy Notes (PPNs)",
  "National Procurement Policy Statement",
  "AI procurement guidance",
  "Transitional arrangements",
];
const steps = [
  ["Scheduled check", "Every working day, allowlisted sources are checked for changed content and modification dates, with retries and back-off."],
  ["Detect & classify", "Versions are compared and each change is classified: law, regulation, binding requirement, guidance, proposal or withdrawn."],
  ["Materiality", "Alerts fire only for effects on eligibility, disclosure, scoring, deadlines, workflow, evidence, audit or security. “No material change” is logged quietly."],
  ["Review & publish", "Source URL, quoted span, effective dates, jurisdiction, impact and recommendation are recorded with an owner and review status."],
  ["Version & rollout", "Experts confirm before any rule changes, with regression tests, effective-date activation, rollback and audit."],
];

export default function Tracker() {
  return (
    <>
      <PageHero image="/static/london-thames-aerial.jpg" alt="Aerial view of the River Thames at sunrise, with the Houses of Parliament on the right" position="70% center" eyebrow="UK procurement & AI compliance tracker" title="Regulatory change, filtered down to what matters to your bid.">
        <p>Procurement rules and AI guidance move constantly. The tracker reads official sources, explains the effect on your bids, and stays silent when nothing material has changed.</p>
      </PageHero>

      <section>
        <Container className="grid gap-14 py-16 sm:py-24 lg:grid-cols-[1fr_1fr]">
          <div>
            <Eyebrow num="01">What it watches</Eyebrow>
            <ul className="mt-6 grid gap-2">
              {covered.map((c) => (
                <li key={c} className="border-b border-line py-3 text-lg font-medium">{c}</li>
              ))}
            </ul>
            <p className="mt-6 font-sans text-xs font-semibold uppercase tracking-wider text-muted">Official sources</p>
            <ul className="mt-3 flex flex-wrap gap-2">
              {sources.map((s) => (
                <li key={s} className="rounded-full border border-ink/30 px-3 py-1.5 font-mono text-sm">{s}</li>
              ))}
            </ul>
          </div>
          <div className="rounded-xl border border-line bg-card p-6 sm:p-8">
            <Eyebrow>Good to know</Eyebrow>
            <p className="mt-4 leading-relaxed">
              The new procurement regime applies to qualifying procurements from <strong>24 February 2025</strong>. Legacy
              rules are assessed for procurements begun earlier, and Scotland and the other devolved regimes are handled separately.
            </p>
            <p className="mt-4 leading-relaxed text-muted">
              The tracker supports decision-making. It is not legal advice or a guarantee of compliance.
            </p>
          </div>
        </Container>
      </section>

      <section aria-labelledby="regime-h" className="border-t border-line">
        <Container className="py-16 sm:py-24">
          <Eyebrow>Which rules apply to a tender?</Eyebrow>
          <h2 id="regime-h" className="mt-4 max-w-3xl text-4xl font-bold sm:text-5xl">The answer depends on where and when it started.</h2>
          <div className="mt-10 overflow-x-auto">
            <table className="w-full min-w-[40rem] border-collapse text-left">
              <caption className="sr-only">Orientation guide to the procurement rules that may apply</caption>
              <thead>
                <tr className="border-b-2 border-ink text-sm uppercase tracking-wider">
                  <th scope="col" className="py-3 pr-6 font-bold">Situation</th>
                  <th scope="col" className="py-3 font-bold">Rules to check</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line align-top">
                {[
                  ["Qualifying procurement started from 24 February 2025 in England, or non-devolved bodies in Wales and Northern Ireland", "Procurement Act 2023 and the Procurement Regulations 2024"],
                  ["Procurement started before that date", "Earlier regulations and their transitional rules"],
                  ["Devolved authorities in Scotland, Wales and Northern Ireland", "Their own legislation, guidance and portals"],
                  ["Frameworks, dynamic markets and call-offs", "The framework or market’s own terms"],
                ].map(([a, b]) => (
                  <tr key={a}><th scope="row" className="py-4 pr-6 font-medium">{a}</th><td className="py-4 text-muted">{b}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-5 max-w-3xl text-sm leading-relaxed text-muted">
            Orientation only. Your tender documents decide which rules bind you, so confirm with the buyer or a qualified adviser. This is not legal advice.
          </p>
        </Container>
      </section>

      <section className="border-y border-line bg-card">
        <Container className="py-16 sm:py-24">
          <Eyebrow num="02">How a change travels</Eyebrow>
          <ol className="mt-10 grid gap-5 md:grid-cols-2 lg:grid-cols-5">
            {steps.map(([t, d], i) => (
              <li key={t} className="rounded-xl border border-line bg-paper p-5">
                <span className="font-mono text-xs text-ember-deep">0{i + 1}</span>
                <h3 className="mt-2 text-xl font-semibold">{t}</h3>
                <p className="mt-2 text-sm leading-relaxed text-muted">{d}</p>
              </li>
            ))}
          </ol>
        </Container>
      </section>

      <section>
        <Container className="grid gap-12 py-16 sm:py-24 lg:grid-cols-2">
          <div>
            <Eyebrow num="03">Example impact record</Eyebrow>
            <h2 className="mt-4 text-3xl font-bold sm:text-5xl">PPN 017, read the way a bid team needs it.</h2>
            <p className="mt-4 leading-relaxed text-muted">
              Each record explains what a change is, what it is not, and what it means for how you prepare bids, then waits for a person to confirm.
            </p>
          </div>
          <div className="rounded-xl border border-ink/80 bg-card p-6 shadow-[0_18px_45px_-18px_rgba(10,10,10,0.35)]">
            <div className="flex items-center justify-between gap-3">
              <p className="font-sans text-xs font-semibold uppercase tracking-wider text-muted">Sample record</p>
              <StatusPill status="Needs review" />
            </div>
            <dl className="mt-5 space-y-4">
              {[
                ["Title", "PPN 017: improving transparency of AI use in procurement"],
                ["Type", "Guidance / information note. Scope depends on the relevant authority and procurement. It is not a general AI prohibition."],
                ["BidSmith impact", "Capture AI use and tender-specific disclosure questions, prevent confidential data being used for training, and support capability and evidence checks."],
                ["Next step", "Reviewer confirms applicability and dates before any rule is issued."],
              ].map(([k, v]) => (
                <div key={k}>
                  <dt className="font-sans text-xs font-semibold uppercase tracking-wider text-muted">{k}</dt>
                  <dd className="mt-1 leading-relaxed">{v}</dd>
                </div>
              ))}
            </dl>
          </div>
        </Container>
      </section>

      <section className="on-dark bg-ink text-onink">
        <Container className="py-14 sm:py-16">
          <h2 className="max-w-2xl text-3xl font-bold sm:text-5xl">The tracker never changes your rules on its own.</h2>
          <p className="mt-4 max-w-2xl leading-relaxed text-onink-muted">
            It proposes; experts confirm. If an official source is unreachable, BidSmith shows the last verified version, marks it stale, and tells you.
          </p>
          <div className="mt-7"><ButtonLink to="/early-access" variant="light">Join early access <ArrowRight width={18} height={18} /></ButtonLink></div>
        </Container>
      </section>
    </>
  );
}
