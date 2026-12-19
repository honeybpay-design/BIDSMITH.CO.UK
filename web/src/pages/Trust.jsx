import { Container, Eyebrow, PageHero, ButtonLink, ImageBand } from "../components/ui.jsx";
import { Link } from "react-router";
import ArrowRight from "icon:arrow-right";

const controls = [
  ["Identity & access", "Sign-in with risk-based multi-factor checks, role-based permissions and tenant-level isolation. Access is denied by default."],
  ["Network & secrets", "Private data stores, encrypted connections, managed secrets, and no secrets in code or logs."],
  ["Privacy", "Data inventory, processor and subprocessor transparency, retention, deletion and export, with a UK GDPR assessment."],
  ["AI protection", "Tender text is treated as untrusted data. No arbitrary tool execution, prompt-injection testing and scoped retrieval."],
  ["Audit", "Append-only events, archived to separate immutable storage with hash verification, so history can be checked."],
  ["Incident & recovery", "Alerts, a named response owner, backups and restore drills. Recovery goals are targets until tested."],
  ["Supply chain", "Locked dependencies, secret scanning, image scanning, reviewed changes and reviewed data migrations."],
];

const gates = [
  ["Quarantine", "No download and no AI processing. Scan status starts as pending."],
  ["Scan & sanitise", "Malware scan, then removal of active content such as macros and embedded scripts, with archive-bomb limits."],
  ["Verify", "Original and clean copy are compared by fingerprint, page count, text and metadata. Signed originals are preserved."],
  ["Promote", "Only files that pass move on. Failure, unknown result or timeout blocks processing or sends it to review."],
];

const targets = [
  ["Requirement extraction", "≥ 98% recall on a labelled, representative dataset"],
  ["Evidence grounding", "100% of critical claims in approved packs linked to valid evidence, or removed"],
  ["Human approval", "100% of exports require an approved version"],
  ["Tenant isolation", "0 cross-tenant exposures in the security test suite, plus external review"],
  ["Recovery", "Recovery point 15 minutes, recovery time 4 hours, proven in a restore drill"],
];

const promises = [
  ["Only the data needed", "We collect only what is needed to do the work. We do not ask for anything we will not use."],
  ["You control retention", "You decide how long your information is kept, and you can ask us to delete it at any time."],
  ["Processed in the UK", "Our commitment is that your data is processed in the UK. Hosting and model locations will be published and reviewed before the pilot starts."],
  ["Never sold", "We never sell your data, and we never share it for advertising."],
  ["Never used to train AI", "We never train AI models on your data. Your bids and evidence stay yours."],
  ["A named person approves", "AI assists, but a named person on your team must approve every version before it can leave BidSmith."],
  ["AI never submits", "AI never submits a bid for you. Sending a bid to a buyer is always your decision."],
];

const readiness = [
  ["Public website, product preview and plans", "Ready now", "The preview uses sample data only."],
  ["Early-access form", "Ready now", "Every request is saved for us to read. Nothing is sent to anyone else."],
  ["Team workspace: private sign-in, bids list and team members", "Ready now", "Each account sees only its own bids and team."],
  ["Deleting your information on request", "Ready now", "Contact us and we will remove it. Self-service deletion is planned."],
  ["Tender reading and compliance matrix", "Ready now", "Paste tender text in your workspace; requirements, deadlines, evidence and scoring rules become matrix rows you can mark met."],
  ["Evidence vault and cited AI drafting", "Ready now", "Evidence is stored in your workspace vault. Drafts use only sentences from your evidence, each with a citation, or say evidence is missing instead of guessing."],
  ["Review, named-person approval and export", "Ready now", "A different named person must approve before Word and PDF packs with an evidence manifest can be downloaded."],
  ["Audit trail you can see", "Ready now", "Your workspace shows who did what, and when."],
  ["Download all your data", "Ready now", "Self-service JSON export of your workspace data and audit trail."],
  ["Document scanning gates", "Ready now", "Evidence is checked for type and size, malware markers, readable text, and secrets or personal-data patterns before it is stored. Blocked documents are not saved."],
  ["Managed UK hosting and organisation sign-in", "Planned for the 2027 pilot", "To be confirmed and published before launch."],
  ["Compliance tracker alerts", "Ready now", "Alerts for deadlines within 14 days, open mandatory requirements, and recorded rule changes."],
];

const aiPoints = [
  ["How it works", "The AI reads the tender and your own approved evidence, then suggests requirements and draft answers. It is a writing and checking assistant. It does not decide, and it does not act on its own."],
  ["Evidence or “I don’t know”", "Every answer must point to the evidence it came from. If the AI cannot find evidence, it says it does not know instead of guessing, and the gap is shown to you."],
  ["The model is recorded", "The name and version of the AI model used for each draft are recorded with it, so you can see exactly what produced a piece of text."],
  ["People stay in charge", "A named person reviews and approves each version. Nothing can be exported without that approval."],
];

const protections = [
  ["Private access", "Ready now", "You sign in to your own workspace and see only your own bids and team."],
  ["Encrypted connections", "Ready now", "Information travelling between your browser and BidSmith is encrypted."],
  ["UK hosting", "Planned for the pilot", "The pilot is planned to be hosted in the UK. We will publish where, and who our suppliers are, before launch."],
  ["Encryption of stored documents", "Planned for the pilot", "Tender documents and evidence are designed to be encrypted when stored."],
  ["Audit trail you can see", "Ready now", "A record of who did what and when, which you can read and check in your workspace."],
  ["Export your data any time", "Ready now", "A self-service JSON export from your workspace."],
];

const roadmap = [
  ["Cyber Essentials", "First step. Planned, not yet held."],
  ["ISO 27001", "Planned after Cyber Essentials. Not yet held."],
  ["Annual external penetration test", "Planned. No test has been carried out yet."],
  ["Privacy impact assessment", "Planned before the pilot. Not yet completed."],
];

function Status({ text }) {
  const ready = text.startsWith("Ready");
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold ${ready ? "bg-moss-soft text-moss" : "bg-card text-muted ring-1 ring-line"}`}>
      <span aria-hidden="true">{ready ? "✓" : "…"}</span>{text}
    </span>
  );
}

export default function Trust() {
  return (
    <>
      <PageHero image="/static/stock_london-tower-bridge-19e140-2.jpg" alt="Tower Bridge crossing the River Thames" eyebrow="Trust & security" title="Built for bids that contain sensitive information.">
        <p>Tender documents and company evidence are confidential. BidSmith is designed so that access, AI and audit are all controlled, and so that we only say what we can prove.</p>
      </PageHero>

      <section aria-labelledby="contact-h" className="border-b border-line bg-card">
        <Container className="py-8 sm:py-10">
          <div className="grid gap-6 md:grid-cols-[auto_1fr] md:items-start md:gap-12">
            <p className="font-mono text-sm text-muted">Last reviewed: 2 December 2026</p>
            <div>
              <h2 id="contact-h" className="text-xl font-bold sm:text-2xl">Security contact</h2>
              <p className="mt-2 leading-relaxed">
                <span className="font-semibold">Mr anon singka</span>, Data Protection Officer, Honey-B2024 Ltd.{" "}
                Email: <a href="mailto:info@bidsmith.co.uk" className="inline-flex min-h-11 items-center break-all font-semibold text-ink underline underline-offset-4">info@bidsmith.co.uk</a>
              </p>
              <p className="mt-1 text-muted">Please contact them with any security or data-protection question or concern.</p>
              <p className="mt-3 leading-relaxed text-muted">
                BidSmith is a product of <span className="font-semibold text-ink">Honey-B2024 Ltd</span> (Companies House
                15744305; ICO registration ZC178845), registered office 3rd Floor, 86-90 Paul Street, London EC2A 4NE.
              </p>
            </div>
          </div>
        </Container>
      </section>

      <section aria-labelledby="promises-h">
        <Container className="py-16 sm:py-24">
          <Eyebrow>Our promises</Eyebrow>
          <h2 id="promises-h" className="mt-4 max-w-3xl text-3xl font-bold sm:text-6xl">Seven promises about your data.</h2>
          <p className="mt-4 max-w-3xl leading-relaxed text-muted">These are commitments we hold ourselves to for the pilot. The table further down shows plainly which parts work today and which are still being built.</p>
          <ol className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {promises.map(([t, d], i) => (
              <li key={t} className="rounded-xl border border-line bg-card p-6">
                <span className="font-mono text-sm text-ember-deep">0{i + 1}</span>
                <h3 className="mt-2 text-xl font-semibold">{t}</h3>
                <p className="mt-2 leading-relaxed text-muted">{d}</p>
              </li>
            ))}
          </ol>
        </Container>
      </section>

      <section aria-labelledby="ready-h" className="border-t border-line">
        <Container className="py-16 sm:py-24">
          <Eyebrow>Ready now, and still to come</Eyebrow>
          <h2 id="ready-h" className="mt-4 max-w-3xl text-3xl font-bold sm:text-6xl">What works today, and what is planned.</h2>
          <p className="mt-4 max-w-3xl leading-relaxed text-muted">If something is not ready, it says so. Nothing in the “planned” rows is available yet.</p>
          <ul className="mt-10 space-y-4 md:hidden">
            {readiness.map(([f, st, n]) => (
              <li key={f} className="rounded-xl border border-line bg-white p-5">
                <h3 className="text-lg font-semibold">{f}</h3>
                <p className="mt-2"><Status text={st} /></p>
                <p className="mt-3 leading-relaxed text-muted">{n}</p>
              </li>
            ))}
          </ul>
          <div className="mt-10 hidden overflow-x-auto rounded-xl border border-line md:block">
            <table className="w-full min-w-[40rem] border-collapse text-left">
              <caption className="sr-only">What is ready now and what is planned for the 2027 pilot (target dates to be confirmed)</caption>
              <thead className="bg-card">
                <tr>
                  <th scope="col" className="px-4 py-3 text-sm font-semibold">Feature</th>
                  <th scope="col" className="px-4 py-3 text-sm font-semibold">Status</th>
                  <th scope="col" className="px-4 py-3 text-sm font-semibold">Note</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {readiness.map(([f, st, n]) => (
                  <tr key={f}>
                    <th scope="row" className="px-4 py-3 align-top font-semibold">{f}</th>
                    <td className="px-4 py-3 align-top"><Status text={st} /></td>
                    <td className="px-4 py-3 align-top text-muted">{n}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Container>
      </section>

      <section aria-labelledby="ai-h" className="border-t border-line bg-card">
        <Container className="py-16 sm:py-24">
          <Eyebrow>AI transparency</Eyebrow>
          <h2 id="ai-h" className="mt-4 max-w-3xl text-3xl font-bold sm:text-6xl">How the AI works, in plain words.</h2>
          <dl className="mt-10 grid gap-5 md:grid-cols-2">
            {aiPoints.map(([t, d]) => (
              <div key={t} className="rounded-xl border border-line bg-white p-6">
                <dt className="text-xl font-semibold">{t}</dt>
                <dd className="mt-2 leading-relaxed text-muted">{d}</dd>
              </div>
            ))}
          </dl>
          <p className="mt-6 text-muted">The AI features are planned for the pilot and are not available yet. Read more in <Link to="/how-we-use-ai" className="text-link font-semibold text-ember-deep">How we use AI</Link>.</p>
        </Container>
      </section>

      <section aria-labelledby="sec-h" className="border-t border-line">
        <Container className="py-16 sm:py-24">
          <Eyebrow>Security</Eyebrow>
          <h2 id="sec-h" className="mt-4 max-w-3xl text-3xl font-bold sm:text-6xl">The protections, and where each one stands.</h2>
          <ul className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {protections.map(([t, st, d]) => (
              <li key={t} className="rounded-xl border border-line bg-card p-6">
                <Status text={st} />
                <h3 className="mt-3 text-xl font-semibold">{t}</h3>
                <p className="mt-2 leading-relaxed text-muted">{d}</p>
              </li>
            ))}
          </ul>
        </Container>
      </section>

      <section aria-labelledby="road-h" className="border-t border-line bg-card">
        <Container className="grid gap-10 py-16 sm:py-24 lg:grid-cols-[1fr_1.1fr]">
          <div>
            <Eyebrow>Assurance roadmap</Eyebrow>
            <h2 id="road-h" className="mt-4 text-3xl font-bold sm:text-5xl">What we plan to earn, in order.</h2>
            <p className="mt-4 leading-relaxed text-muted">We do not hold any security certification yet, and we have not had a penetration test. Everything below is planned, not done. We will only claim each one once we have it.</p>
          </div>
          <ol className="space-y-4">
            {roadmap.map(([t, d], i) => (
              <li key={t} className="flex gap-4 rounded-xl border border-line bg-white p-5">
                <span className="font-mono text-sm text-ember-deep">0{i + 1}</span>
                <div>
                  <h3 className="text-lg font-semibold">{t} <span className="ml-2 align-middle"><Status text="Planned, not done" /></span></h3>
                  <p className="mt-1 text-muted">{d}</p>
                </div>
              </li>
            ))}
          </ol>
        </Container>
      </section>

      <section aria-labelledby="price-h" className="border-t border-line">
        <Container className="py-12 sm:py-14">
          <h2 id="price-h" className="text-2xl font-bold sm:text-3xl">What does it cost?</h2>
          <p className="mt-3 max-w-3xl leading-relaxed text-muted">Pricing will be shown on the <Link to="/pricing" className="text-link font-semibold text-ember-deep">Plans page</Link> when it is confirmed. Nothing is charged until you choose a plan.</p>
        </Container>
      </section>

      <section className="border-t border-line">
        <Container className="py-16 sm:py-24">
          <Eyebrow num="01">Control baseline (design)</Eyebrow>
          <h2 className="mt-4 max-w-3xl text-3xl font-bold sm:text-6xl">Seven areas, designed in from the start.</h2>
          <ul className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {controls.map(([t, d]) => (
              <li key={t} className="rounded-xl border border-line bg-card p-6">
                <h3 className="text-xl font-semibold">{t}</h3>
                <p className="mt-2 leading-relaxed text-muted">{d}</p>
              </li>
            ))}
          </ul>
        </Container>
      </section>

      <section className="on-dark bg-ink text-onink">
        <Container className="py-16 sm:py-24">
          <Eyebrow num="02" dark>Every uploaded document</Eyebrow>
          <h2 className="mt-4 max-w-3xl text-3xl font-bold sm:text-6xl">Four gates before anything is trusted.</h2>
          <ol className="mt-10 grid gap-px overflow-hidden rounded-xl border border-onink/20 bg-onink/20 md:grid-cols-4">
            {gates.map(([t, d], i) => (
              <li key={t} className="bg-ink p-6">
                <span className="font-mono text-sm text-ember-soft">0{i + 1}</span>
                <h3 className="mt-4 text-xl font-semibold">{t}</h3>
                <p className="mt-2 text-[0.95rem] leading-relaxed text-onink-muted">{d}</p>
              </li>
            ))}
          </ol>
          <p className="mt-6 max-w-3xl leading-relaxed text-onink-muted">
            A passed virus scan alone is not a guarantee a document is safe. If a document needs sanitising and the
            sanitising step is unavailable, BidSmith blocks it rather than letting it through.
          </p>
        </Container>
      </section>

      <section>
        <Container className="grid gap-12 py-16 sm:py-24 lg:grid-cols-[1fr_1.1fr]">
          <div>
            <Eyebrow num="03">Honest by default</Eyebrow>
            <h2 className="mt-4 text-3xl font-bold sm:text-5xl">What we won’t claim.</h2>
            <p className="mt-4 leading-relaxed text-muted">
              We will not claim Cyber Essentials, ISO or any other certification until we actually hold it. Where model
              processing happens, which subprocessors are involved and how long data is retained will be published and
              reviewed before launch. A UK data-centre location alone does not guarantee UK-only processing.
            </p>
          </div>
          <div>
            <h3 className="font-sans text-xs font-semibold uppercase tracking-wider text-muted">Design targets · not yet validated</h3>
            <dl className="mt-4 divide-y divide-line border-y border-line">
              {targets.map(([k, v]) => (
                <div key={k} className="grid gap-1 py-4 sm:grid-cols-[11rem_1fr] sm:gap-6">
                  <dt className="font-semibold">{k}</dt>
                  <dd className="text-muted">{v}</dd>
                </div>
              ))}
            </dl>
            <p className="mt-4 text-sm leading-relaxed text-muted">
              These are acceptance criteria for launch, not test results or guarantees.
            </p>
          </div>
        </Container>
      </section>

      <ImageBand
        image="/static/stock_london-tower-bridge-19e140-0.jpg"
        alt="Tower Bridge over the River Thames under a clear blue sky"
        position="65% center"
        align="right"
        eyebrow="Designed to be checked"
        title="Trust is something you can inspect, not just read about."
      >
        <p>Targets are labelled as targets until they are tested, and no certification is claimed that has not been earned.</p>
      </ImageBand>

      <section className="border-t border-line bg-card">
        <Container className="py-14 text-center sm:py-16">
          <h2 className="text-3xl font-bold sm:text-5xl">Questions about security or data handling?</h2>
          <p className="mx-auto mt-3 max-w-xl text-muted">Say so when you join early access, and we’ll make sure your questions are answered before you upload anything.</p>
          <div className="mt-6"><ButtonLink to="/early-access">Join early access <ArrowRight width={18} height={18} /></ButtonLink></div>
        </Container>
      </section>
    </>
  );
}
