import { Container, Eyebrow, ButtonLink, PageHero, ImageBand } from "../components/ui.jsx";
import ArrowRight from "icon:arrow-right";

const journey = [
  ["Discover & qualify", "Discover notices from official sources, then assess eligibility, deadlines and risk with a bid / no-bid review."],
  ["Ingest & review", "Upload the tender pack. Requirements are extracted with their source page, and you confirm each one."],
  ["Evidence & draft", "Match company evidence to each requirement. Cited draft answers are generated from authorised evidence only."],
  ["Verify & approve", "Citations, numbers, conflicts, completeness and word limits are checked. A reviewer approves the exact version."],
  ["Export & archive", "Generate Word and PDF packs with an evidence manifest. Submit manually, then archive with the audit history."],
];

const screens = [
  ["Overview / Opportunities", "Deadlines, new notices, status and filters"],
  ["Bid Workspace / Tender Reader", "Source document alongside requirement, page and version"],
  ["Answer Editor / Evidence Vault", "Answers, supporting evidence, citations, issues and status"],
  ["Compliance / Review & Export", "Applicable rules, AI disclosure, approvals and export packs"],
  ["Settings / Audit", "Members, permissions, billing, retention and history"],
];

const roles = [
  ["Owner", "Membership and billing"],
  ["Bid Manager", "Creates and manages bids"],
  ["Writer", "Drafts answers"],
  ["Reviewer", "Approves exact versions"],
  ["Viewer", "Authorised read-only access"],
];

const bidStates = ["Draft", "Intake review", "Evidence ready", "Drafting", "Review", "Approved", "Exported"];

const pipeline = [
  ["Upload", "Real file type, size and archive limits are validated. The original is fingerprinted and placed in quarantine."],
  ["Security gate", "Malware scan and content sanitising produce a clean copy, or block the file for review."],
  ["Extract", "Native PDF, Word and Excel parsing first; OCR only for image pages. Every page is accounted for."],
  ["Normalise & link", "Questions, constraints, criteria, dates and evidence are mapped into one consistent structure."],
  ["Validate & promote", "Conflicts, confidence and page coverage are checked. A person confirms before data is trusted."],
];

export default function Platform() {
  return (
    <>
      <PageHero image="/static/stock_london-eye-shard-93e35e-2.jpg" alt="Aerial view of The Shard and the Thames in London at sunset" position="30% center" eyebrow="The platform" title="A complete bid lifecycle in one workspace.">
        <p>From the first notice to the archived pack, BidSmith keeps requirements, evidence, drafts and approvals connected, so nothing important lives in someone’s inbox.</p>
        <p className="mt-3 text-base">This page describes the planned design. The core workflow is planned for a pilot in 2027, with dates to be confirmed.</p>
      </PageHero>

      <section>
        <Container className="py-16 sm:py-24">
          <Eyebrow num="01">End-to-end journey</Eyebrow>
          <ol className="mt-10 border-t border-ink">
            {journey.map(([t, d], i) => (
              <li key={t} className="grid gap-2 border-b border-line py-7 md:grid-cols-[5rem_1fr_1.6fr] md:gap-8">
                <span className="font-mono text-sm text-ember-deep">0{i + 1}</span>
                <h2 className="text-2xl font-bold">{t}</h2>
                <p className="leading-relaxed text-muted">{d}</p>
              </li>
            ))}
          </ol>
        </Container>
      </section>

      <section className="border-y border-line bg-card">
        <Container className="grid gap-14 py-16 sm:py-24 lg:grid-cols-2">
          <div>
            <Eyebrow num="02">Workspace screens</Eyebrow>
            <h2 className="mt-4 text-3xl font-bold sm:text-5xl">Five places you’ll work.</h2>
            <dl className="mt-8 divide-y divide-line border-y border-line">
              {screens.map(([t, d]) => (
                <div key={t} className="py-4">
                  <dt className="font-semibold">{t}</dt>
                  <dd className="mt-1 text-muted">{d}</dd>
                </div>
              ))}
            </dl>
          </div>
          <div>
            <Eyebrow num="03">Roles &amp; access</Eyebrow>
            <h2 className="mt-4 text-3xl font-bold sm:text-5xl">The right people, the right access.</h2>
            <ul className="mt-8 grid gap-3 sm:grid-cols-2">
              {roles.map(([t, d]) => (
                <li key={t} className="rounded-lg border border-line bg-paper p-4">
                  <p className="font-display text-lg font-semibold">{t}</p>
                  <p className="mt-1 text-sm text-muted">{d}</p>
                </li>
              ))}
            </ul>
            <p className="mt-5 leading-relaxed text-muted">
              Support staff have no default access to your tenders. Temporary access needs approval and always leaves an audit event.
            </p>
          </div>
        </Container>
      </section>

      <section>
        <Container className="py-16 sm:py-24">
          <Eyebrow num="04">Document &amp; evidence engine</Eyebrow>
          <h2 className="mt-4 max-w-3xl text-3xl font-bold sm:text-6xl">Every page read. Every claim traceable.</h2>
          <ol className="mt-10 grid gap-4 md:grid-cols-5">
            {pipeline.map(([t, d], i) => (
              <li key={t} className="rounded-xl border border-line bg-card p-5">
                <span className="font-mono text-xs text-ember-deep">STEP {i + 1}</span>
                <h3 className="mt-2 text-xl font-semibold">{t}</h3>
                <p className="mt-2 text-sm leading-relaxed text-muted">{d}</p>
              </li>
            ))}
          </ol>
          <div className="mt-10 grid gap-8 lg:grid-cols-2">
            <div className="rounded-xl bg-ink p-6 text-onink">
              <p className="font-sans text-xs font-semibold uppercase tracking-wider text-ember-soft">Evidence metadata · every item</p>
              <ul className="mt-4 space-y-2 font-mono text-sm leading-relaxed">
                <li>document_version · sha256</li>
                <li>page / sheet / paragraph / span</li>
                <li>extractor_version · confidence</li>
                <li>review_status · reviewer · timestamp</li>
                <li>derived_from · security report</li>
              </ul>
            </div>
            <div>
              <h3 className="text-2xl font-semibold">When an addendum arrives</h3>
              <p className="mt-3 leading-relaxed text-muted">
                A new addendum triggers a requirement comparison and invalidates the answer approvals it affects. Frozen
                documents are never silently modified, and original files stay in a restricted vault, with AI working only
                from clean, security-checked copies.
              </p>
            </div>
          </div>
        </Container>
      </section>

      <section className="on-dark bg-ink text-onink">
        <Container className="py-16 sm:py-20">
          <Eyebrow num="05" dark>Bid status</Eyebrow>
          <h2 className="mt-4 text-3xl font-bold sm:text-5xl">Every transition is enforced, not suggested.</h2>
          <ol className="mt-8 flex flex-wrap items-center gap-x-2 gap-y-3">
            {bidStates.map((s, i) => (
              <li key={s} className="flex items-center gap-2">
                <span className="rounded-full border border-onink/40 px-4 py-2 text-sm font-medium">{s}</span>
                {i < bidStates.length - 1 && <ArrowRight width={16} height={16} className="text-ember-soft" />}
              </li>
            ))}
          </ol>
          <p className="mt-6 max-w-2xl leading-relaxed text-onink-muted">
            Only approved, applicable versions can be exported. Retries never duplicate results, and an addendum sends
            affected answers back for review.
          </p>
          <div className="mt-8"><ButtonLink to="/early-access" variant="light">Join early access <ArrowRight width={18} height={18} /></ButtonLink></div>
        </Container>
      </section>
      <ImageBand
        image="/static/stock_london-eye-shard-93e35e-1.jpg"
        alt="The River Thames running through London towards the Houses of Parliament"
        position="center 70%"
        eyebrow="One workspace"
        title="Your whole bid team, looking at the same page."
      >
        <p>Writers, reviewers and approvers share one source of truth, from the first notice to the archived pack.</p>
      </ImageBand>
    </>
  );
}
