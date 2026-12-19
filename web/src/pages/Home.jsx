import { Link } from "react-router";
import ArrowRight from "icon:arrow-right";
import Radar from "icon:radar";
import FileSearch from "icon:file-search";
import Library from "icon:library";
import PenLine from "icon:pen-line";
import ShieldCheck from "icon:shield-check";
import FileDown from "icon:file-down";
import ScrollText from "icon:scroll-text";
import Scale from "icon:scale";
import ListChecks from "icon:list-checks";
import Ban from "icon:ban";
import Check from "icon:check";
import Clock from "icon:clock";
import { Container, Eyebrow, ButtonLink, StatusPill, ImageBand, Faq, Words, BuildBackdrop } from "../components/ui.jsx";
import { LOGO_DATA } from "../components/logoData.js";

function EvidenceCard() {
  return (
    <figure className="rise rise-3 relative">
      <div className="rounded-xl border border-ink/80 bg-card shadow-[0_18px_45px_-18px_rgba(10,10,10,0.35)]">
        <div className="flex items-center justify-between gap-3 border-b border-line px-4 py-3 sm:px-5">
          <div>
            <p className="font-mono text-xs text-muted">Requirement Q4.2 · Mandatory · 500 words</p>
            <p className="mt-0.5 font-display text-lg font-semibold">Health and safety management</p>
          </div>
          <span className="hidden rounded bg-ink px-2 py-1 font-mono text-[0.7rem] uppercase tracking-wider text-onink sm:inline">Draft v3</span>
        </div>
        <div className="px-4 py-4 sm:px-5">
          <p className="text-[0.95rem] leading-relaxed">
            We operate a documented health and safety management system, reviewed annually by our directors
            <sup className="mx-0.5 rounded bg-moss-soft px-1 font-mono text-[0.7rem] font-semibold text-moss">1</sup>
            and applied on every site, most recently on the Riverside depot refit
            <sup className="mx-0.5 rounded bg-moss-soft px-1 font-mono text-[0.7rem] font-semibold text-moss">2</sup>
            . Our public liability cover meets the stated minimum
            <sup className="mx-0.5 rounded bg-amber-soft px-1 font-mono text-[0.7rem] font-semibold text-amber-ink">3</sup>
            .
          </p>
        </div>
        <ul className="divide-y divide-line border-t border-line">
          {[
            ["1", "H&S policy v3.1 · p.4", "sha256 9f2c…e1a7", "Verified"],
            ["2", "Case study: Riverside depot refit · p.2", "sha256 41bd…0c93", "Verified"],
            ["3", "Insurance certificate · expires 14 Mar 2027", "sha256 c7a0…58d2", "Needs review"],
          ].map(([n, title, hash, status]) => (
            <li key={n} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3 sm:px-5">
              <div className="min-w-0">
                <p className="text-sm font-medium"><span className="mr-2 font-mono text-muted">[{n}]</span>{title}</p>
                <p className="mt-0.5 font-mono text-xs text-muted">{hash}</p>
              </div>
              <StatusPill status={status} />
            </li>
          ))}
        </ul>
        <div className="flex items-center justify-between gap-3 rounded-b-xl bg-ink px-4 py-3 text-onink sm:px-5">
          <p className="text-sm">Export locked until a reviewer approves this version.</p>
          <span className="font-mono text-xs text-ember-soft">1 item to review</span>
        </div>
      </div>
      <figcaption className="mt-5 font-mono text-xs text-muted">Illustration using sample data.</figcaption>
    </figure>
  );
}

const journey = [
  ["01", "Discover & qualify", "Find notices from official sources and judge eligibility, deadlines and risk before you commit.", Radar],
  ["02", "Ingest & review", "Upload the tender pack. Requirements are extracted and you confirm each one.", FileSearch],
  ["03", "Evidence & draft", "Match your own evidence to each question and generate cited draft answers.", PenLine],
  ["04", "Verify & approve", "Check claims, numbers and word limits. A reviewer approves the exact version.", ShieldCheck],
  ["05", "Export & archive", "Produce Word and PDF packs with an evidence manifest, then submit manually.", FileDown],
];

const principles = [
  ["Evidence-first", "Material claims must trace to verifiable evidence. Source documents stay separate from AI-generated content."],
  ["Human in control", "A reviewer approves the exact version before export. There is no autonomous submission."],
  ["AI that abstains", "When evidence is thin or the legal position is unclear, BidSmith says “Needs review”, not a confident guess."],
  ["Auditable by design", "Every approval, edit and export leaves a tamper-evident record you can inspect later."],
];

const features = [
  [Radar, "Tender discovery", "Filter official notices and run a structured bid / no-bid assessment."],
  [FileSearch, "Document analysis", "PDF, Word and Excel tender packs read page by page, with every page accounted for."],
  [ListChecks, "Compliance matrix", "Every mandatory requirement, criterion and deadline mapped in one place."],
  [Library, "Evidence vault", "Policies, case studies and certificates, versioned, with expiry dates and owners."],
  [PenLine, "Cited drafting", "Answers built from authorised evidence, with missing evidence flagged, never invented."],
  [ScrollText, "Audit trail", "A time-stamped history of who did what, to which version, and when."],
];

export default function Home() {
  return (
    <>
      <section className="on-dark relative flex min-h-[34rem] items-end overflow-hidden bg-ink text-onink sm:min-h-[44rem] lg:min-h-[52rem]">
        <img
          src="/static/stock_build-crane-9afa59-0.jpg"
          alt="Rotating views of London: tower cranes beside skyscrapers under construction in the City, and Tower Bridge over the River Thames"
          className="absolute inset-0 h-full w-full object-cover object-[62%_center]"
        />
        <BuildBackdrop />
        <div className="absolute inset-0 bg-gradient-to-t from-ink/90 via-ink/50 to-ink/20 lg:bg-gradient-to-r lg:from-ink/85 lg:via-ink/35 lg:to-ink/0" />
        <Container className="relative py-14 sm:py-24 lg:py-28">
          <div className="max-w-3xl">
            <div className="rise"><Eyebrow dark>Bid management for UK public procurement</Eyebrow></div>
            <h1 className="mt-5 text-[3.1rem] font-bold leading-[1.02] sm:text-7xl lg:text-[6rem]">
              <Words text="Bids built on" start={0.1} />{" "}
              <span className="word bg-sky px-2 text-ink [box-decoration-break:clone]" style={{ animationDelay: "0.5s" }}>evidence,</span>{" "}
              <Words text="not guesswork." start={0.65} />
            </h1>
            <p className="rise rise-2 mt-6 max-w-2xl text-lg leading-relaxed text-white sm:text-xl">
              BidSmith takes public-sector tenders from discovery to approved export, with every material claim traced
              to a source document and a person signing off every version.
            </p>
            <div className="rise rise-3 mt-8 flex flex-col gap-3 sm:flex-row">
              <ButtonLink to="/early-access" className="sm:min-h-12 sm:px-8">Join early access <ArrowRight width={18} height={18} /></ButtonLink>
              <ButtonLink to="/preview" variant="ghostDark" className="sm:min-h-12 sm:px-8">See the product preview</ButtonLink>
            </div>
            <p className="rise rise-4 mt-6 font-mono text-xs leading-relaxed text-white">
              No credit card required · Sample data preview
            </p>
            <p className="rise rise-4 mt-3 font-mono text-xs leading-relaxed text-white">
              Designed around the Procurement Act 2023 and PPN 017 (transparency of AI use) · AI assists, it never submits a bid for you
            </p>
          </div>
        </Container>
      </section>

      <section className="bg-grid border-b border-line">
        <Container className="grid items-center gap-12 py-16 sm:py-24 lg:grid-cols-[0.9fr_1.1fr] lg:gap-16">
          <div>
            <Eyebrow>Evidence-first drafting</Eyebrow>
            <h2 className="mt-4 text-4xl font-bold sm:text-6xl">Every claim shows where it came from.</h2>
            <p className="mt-5 text-lg leading-relaxed text-muted">
              Drafts are built from evidence your company has authorised. Each statement carries a numbered citation, and anything
              unsupported is flagged for a person to review, never filled in with a confident guess.
            </p>
            <ul className="mt-6 space-y-3">
              {["Citations link to the document and page", "Expiring evidence is flagged before it is used", "Export stays locked until a reviewer approves"].map((t) => (
                <li key={t} className="flex gap-3 text-lg"><Check width={24} height={24} className="mt-0.5 shrink-0 text-ember" />{t}</li>
              ))}
            </ul>
          </div>
          <EvidenceCard />
        </Container>
      </section>

      <section className="on-dark bg-ink text-onink">
        <Container className="py-16 sm:py-24">
          <Eyebrow num="01" dark>The bid journey</Eyebrow>
          <h2 className="mt-4 max-w-2xl text-3xl font-bold sm:text-6xl">One complete lifecycle, from notice to archive.</h2>
          <ol className="mt-12 grid gap-px overflow-hidden rounded-xl border border-onink/20 bg-onink/20 md:grid-cols-2 lg:grid-cols-5">
            {journey.map(([n, title, text, Icon]) => (
              <li key={n} className="bg-ink p-6">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-sm text-ember-soft">{n}</span>
                  <Icon width={22} height={22} className="text-ember-soft" />
                </div>
                <h3 className="mt-6 text-xl font-semibold">{title}</h3>
                <p className="mt-2 text-[0.95rem] leading-relaxed text-onink-muted">{text}</p>
              </li>
            ))}
          </ol>
          <div className="mt-8">
            <Link to="/platform" className="text-link inline-flex min-h-11 items-center gap-2 font-semibold text-ember-soft">
              Explore the platform <ArrowRight width={18} height={18} />
            </Link>
          </div>
        </Container>
      </section>

      <section className="relative overflow-hidden">
        <img src={LOGO_DATA} alt="" aria-hidden="true" className="pointer-events-none absolute left-1/2 top-1/2 aspect-square w-[min(88vw,520px)] min-w-[320px] -translate-x-1/2 -translate-y-1/2 select-none rounded-full opacity-[0.14]" />
        <Container className="relative z-10 py-16 sm:py-24">
          <Eyebrow num="02">Principles</Eyebrow>
          <h2 className="mt-4 max-w-3xl text-3xl font-bold sm:text-6xl">Fast drafting is easy. Defensible drafting is the hard part.</h2>
          <div className="mt-12 grid gap-x-12 gap-y-10 sm:grid-cols-2">
            {principles.map(([t, d], i) => (
              <div key={t} className="border-t-2 border-ink pt-5">
                <p className="font-mono text-xs text-ember-deep">0{i + 1}</p>
                <h3 className="mt-2 text-2xl font-semibold">{t}</h3>
                <p className="mt-2 leading-relaxed text-muted">{d}</p>
              </div>
            ))}
          </div>
        </Container>
      </section>

      <section className="border-y border-line bg-card">
        <Container className="py-16 sm:py-24">
          <Eyebrow num="03">Inside the first release (planned)</Eyebrow>
          <h2 className="mt-4 max-w-3xl text-3xl font-bold sm:text-6xl">Everything one bid team needs, nothing it doesn’t.</h2>
          <ul className="mt-12 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {features.map(([Icon, t, d]) => (
              <li key={t} className="rounded-xl border border-line bg-paper p-6">
                <Icon width={26} height={26} className="text-ember" />
                <h3 className="mt-4 text-xl font-semibold">{t}</h3>
                <p className="mt-2 leading-relaxed text-muted">{d}</p>
              </li>
            ))}
          </ul>
        </Container>
      </section>

      <section>
        <Container className="grid gap-12 py-16 sm:py-24 lg:grid-cols-2 lg:items-center">
          <div>
            <Eyebrow num="04">UK procurement &amp; AI compliance tracker</Eyebrow>
            <h2 className="mt-4 text-3xl font-bold sm:text-6xl">The rules change. Your bids shouldn’t fall behind.</h2>
            <p className="mt-5 text-lg leading-relaxed text-muted">
              BidSmith watches the Procurement Act 2023, the 2024 Regulations, Procurement Policy Notes and AI
              procurement guidance. It raises an alert only when a change could affect your eligibility, disclosures,
              scoring or deadlines, and an expert confirms before any rule changes.
            </p>
            <div className="mt-7"><ButtonLink to="/compliance-tracker" variant="dark">How the tracker works <ArrowRight width={18} height={18} /></ButtonLink></div>
          </div>
          <div className="rounded-xl border border-ink/80 bg-card p-6 shadow-[0_18px_45px_-18px_rgba(10,10,10,0.35)]">
            <div className="flex items-center justify-between gap-3">
              <p className="font-sans text-xs font-semibold uppercase tracking-wider text-muted">Impact record · example</p>
              <StatusPill status="Needs review" />
            </div>
            <h3 className="mt-3 text-2xl font-semibold">PPN 017 — transparency of AI use</h3>
            <dl className="mt-4 space-y-3 text-[0.95rem]">
              <div><dt className="font-sans text-xs font-semibold uppercase text-muted">Type</dt><dd>Guidance / information note, not a general ban on AI</dd></div>
              <div><dt className="font-sans text-xs font-semibold uppercase text-muted">BidSmith impact</dt><dd>Capture AI use and tender-specific disclosure questions; keep confidential data out of model training.</dd></div>
              <div><dt className="font-sans text-xs font-semibold uppercase text-muted">Before any rule is issued</dt><dd>A reviewer confirms applicability and dates.</dd></div>
            </dl>
          </div>
        </Container>
      </section>

      <section className="on-dark bg-ink-2 text-onink">
        <Container className="py-16 sm:py-20">
          <div className="flex items-center gap-3"><Ban width={22} height={22} className="text-ember-soft" /><Eyebrow dark>What BidSmith will not do</Eyebrow></div>
          <div className="mt-8 grid gap-8 md:grid-cols-3">
            {[
              ["Submit for you", "No autonomous submission. You export the approved pack and submit it yourself."],
              ["Promise a win", "BidSmith improves how you prepare. It cannot guarantee contract awards."],
              ["Replace advice", "Policy monitoring supports decisions. It is not a legal opinion or assurance."],
            ].map(([t, d]) => (
              <div key={t}>
                <h3 className="text-2xl font-semibold">{t}</h3>
                <p className="mt-2 leading-relaxed text-onink-muted">{d}</p>
              </div>
            ))}
          </div>
        </Container>
      </section>

      <ImageBand
        image="/static/london-thames-aerial.jpg"
        alt="Aerial view of the River Thames at sunrise, with the Houses of Parliament on the right"
        position="75% center"
        eyebrow="Built for UK buyers and bidders"
        title="From Westminster policy to your submission."
      >
        <p>Procurement rules are written in Westminster and felt in every bid room across the UK. BidSmith keeps your team close to both.</p>
      </ImageBand>

      <section aria-labelledby="status-h" className="border-b border-line">
        <Container className="py-16 sm:py-24">
          <Eyebrow>Where BidSmith is today</Eyebrow>
          <h2 id="status-h" className="mt-4 max-w-3xl text-4xl font-bold sm:text-6xl">Honest about what exists, and what is still to come.</h2>
          <div className="mt-12 grid gap-6 lg:grid-cols-2">
            <div className="rounded-xl border-2 border-ink p-6 sm:p-8">
              <p className="flex items-center gap-2 text-sm font-bold uppercase tracking-wider text-ember-deep"><Check width={20} height={20} /> Ready to try</p>
              <ul className="mt-5 space-y-4 text-lg">
                <li><strong>Product preview.</strong> <span className="text-muted">Explore an opportunity list and a bid / no-bid review, using sample data.</span></li>
                <li><strong>Team workspace.</strong> <span className="text-muted">Create a private space and add the people who write, review and approve your bids.</span></li>
                <li><strong>Early-access list.</strong> <span className="text-muted">Tell us about your bid team; every request is saved for us to read.</span></li>
              </ul>
            </div>
            <div className="rounded-xl border border-line bg-card p-6 sm:p-8">
              <p className="flex items-center gap-2 text-sm font-bold uppercase tracking-wider text-muted"><Clock width={20} height={20} /> Planned for the 2027 pilot · dates to be confirmed</p>
              <ul className="mt-5 space-y-4 text-lg">
                <li><strong>Tender reading and compliance matrix.</strong> <span className="text-muted">Upload a tender pack and confirm each extracted requirement.</span></li>
                <li><strong>Evidence vault and cited drafting.</strong> <span className="text-muted">Draft answers from your own authorised evidence.</span></li>
                <li><strong>Review, approval and export.</strong> <span className="text-muted">Word and PDF packs with an evidence manifest.</span></li>
                <li><strong>Compliance tracker alerts.</strong> <span className="text-muted">Material rule changes explained for your bids.</span></li>
              </ul>
            </div>
          </div>
        </Container>
      </section>

      <section aria-labelledby="fit-h" className="border-y border-line bg-card">
        <Container className="grid gap-10 py-16 sm:py-24 lg:grid-cols-2">
          <div>
            <Eyebrow>Is BidSmith right for you?</Eyebrow>
            <h2 id="fit-h" className="mt-4 text-4xl font-bold sm:text-6xl">Built for careful bid teams.</h2>
          </div>
          <div className="grid gap-8 sm:grid-cols-2">
            <div>
              <h3 className="text-xl font-bold">A good fit if you</h3>
              <ul className="mt-4 space-y-3 leading-relaxed">
                {["respond to UK public-sector tenders", "want every answer traceable to evidence", "need a named person to approve each version"].map((t) => <li key={t} className="flex gap-3"><Check width={20} height={20} className="mt-1 shrink-0 text-ember" />{t}</li>)}
              </ul>
            </div>
            <div>
              <h3 className="text-xl font-bold">Not the tool if you want</h3>
              <ul className="mt-4 space-y-3 leading-relaxed">
                {["bids submitted automatically", "a guaranteed contract award", "legal advice on your tender"].map((t) => <li key={t} className="flex gap-3"><Ban width={20} height={20} className="mt-1 shrink-0 text-muted" />{t}</li>)}
              </ul>
            </div>
          </div>
        </Container>
      </section>

      <section aria-labelledby="faq-h">
        <Container className="grid gap-10 py-16 sm:py-24 lg:grid-cols-[0.8fr_1.2fr] lg:gap-16">
          <div>
            <Eyebrow>Questions</Eyebrow>
            <h2 id="faq-h" className="mt-4 text-4xl font-bold sm:text-6xl">Straight answers.</h2>
          </div>
          <Faq items={[
            ["Does BidSmith submit bids for me?", "No. You export the approved pack and submit it yourself through the buyer’s portal. There is no autonomous submission."],
            ["Can the AI invent facts about my company?", "Drafts use only evidence your company has supplied and authorised. Where evidence is missing, the answer is marked “Needs review” and a person decides what happens next."],
            ["Will BidSmith help me win?", "It aims to make preparation faster and more consistent, but no tool can guarantee a contract award."],
            ["Which UK rules does it follow?", "The tracker is designed around the Procurement Act 2023 regime, with earlier and devolved rules handled separately. It supports your decisions and is not legal advice."],
            ["What does it cost?", "No prices have been announced yet. There are three plans (Paid pilot, Team and Enterprise), and each shows “Pricing to be announced” on the Plans page. Early-access members help shape plans and pricing, and nothing is charged until you choose a plan."],
            ["Is the product available yet?", "The preview and team workspace are ready to try. The core bid workflow is planned for a pilot in 2027, with dates to be confirmed."],
          ]} />
        </Container>
      </section>

      <section className="bg-grid border-t border-line">
        <Container className="py-20 text-center sm:py-24">
          <Scale width={30} height={30} className="mx-auto text-ember" />
          <h2 className="mx-auto mt-5 max-w-2xl text-3xl font-bold sm:text-6xl">Help shape the first release.</h2>
          <p className="mx-auto mt-5 max-w-xl text-lg leading-relaxed text-muted">
            Early-access members see the workspace first and influence plans and pricing. Tell us about your bid team.
          </p>
          <div className="mt-8"><ButtonLink to="/early-access">Join early access <ArrowRight width={18} height={18} /></ButtonLink></div>
        </Container>
      </section>

      <section aria-labelledby="mosaic-h" className="bg-white">
        <Container className="py-16 sm:py-24">
          <Eyebrow>Time back for your team</Eyebrow>
          <h2 id="mosaic-h" className="mt-4 max-w-3xl text-4xl font-bold sm:text-6xl">Less time on paperwork. More time for what matters.</h2>
          <p className="mt-5 max-w-2xl text-lg leading-relaxed text-muted sm:text-xl">BidSmith is designed to take on the repetitive document work, such as reading tender packs and building compliance matrices, so your team can spend the hours it saves on things that matter to them. Your people still review and approve every answer.</p>
          <img
            src="/static/london-gherkin-buses.jpg"
            alt="Red London buses on a busy street with the Gherkin rising between office towers"
            loading="lazy"
            className="mt-10 aspect-[4/3] w-full rounded-xl object-cover sm:aspect-[16/10] lg:aspect-[16/9]"
          />
        </Container>
      </section>
    </>
  );
}
