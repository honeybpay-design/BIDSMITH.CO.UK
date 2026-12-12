import { useState } from "react";
import * as api from "../lib/api.js";
import { Container, Eyebrow, PageHero, ButtonLink } from "../components/ui.jsx";
import { Link } from "react-router";
import Check from "icon:check";

const plans = [
  {
    name: "Paid pilot",
    who: "One organisation, with a named bid lead and reviewer, trying the workflow on agreed live bids.",
    points: ["Assisted setup", "A capped number of agreed live bids", "Evidence vault and cited drafting, once available", "Review, approval and export"],
  },
  {
    name: "Team",
    who: "Bid teams with a review workflow.",
    featured: true,
    points: ["Review workflow with named reviewers", "Evidence reuse across bids", "Larger usage allowances", "Compliance tracker alerts"],
  },
  {
    name: "Enterprise",
    who: "Larger organisations with specific needs.",
    points: ["Custom retention periods", "Single sign-on, where required", "Isolation options", "Advanced support"],
  },
];

const faqs = [
  ["When will plans and prices be confirmed?", "Prices and allowances have not been decided or announced yet. They will be shown on this page once confirmed. Join early access if you would like to hear first. There is nothing to buy yet, so nothing is charged."],
  ["What do usage limits cover?", "Plans are expected to set limits on things like seats, active bids, document pages that need text recognition (OCR), and AI usage. The exact limits have not been decided and will be published with the plans."],
  ["Will prices include VAT?", "When prices are announced, this page will state clearly whether VAT is included."],
  ["Can I export my data?", "Self-service data export is planned for the 2027 pilot, and is not available yet. Until then you can ask us to provide or delete your information. How long data is kept, and what happens after a trial or cancellation, will be set out before any plan is sold."],
  ["Are there any success fees or card details held?", "No. No fee is tied to tenders won, and BidSmith does not store card numbers. Payments, once offered, are planned to go through a hosted payment provider."],
  ["Is Enterprise available now?", "Not yet. No plan can be bought yet, Enterprise included. If you have specific needs such as custom retention or single sign-on, tell us in the early-access form and we will get in touch."],
];

function Points({ p, tick }) {
  return (
    <ul className="mt-6 flex-1 space-y-3">
      {p.points.map((pt) => (
        <li key={pt} className="flex gap-3">
          <Check width={20} height={20} className={"mt-0.5 shrink-0 " + tick} />
          <span>{pt}</span>
        </li>
      ))}
    </ul>
  );
}

function LightPlan({ p }) {
  return (
    <div className="flex h-full flex-col rounded-xl border border-line bg-card p-7">
      <h2 className="text-3xl font-bold">{p.name}</h2>
      <p className="mt-2 text-muted">{p.who}</p>
      <p className="mt-6 font-display text-2xl text-ember-deep">Pricing to be announced</p>
      <Points p={p} tick="text-moss" />
      <ButtonLink to="/early-access" variant="dark" className="mt-8">Join early access</ButtonLink>
    </div>
  );
}

function DarkPlan({ p }) {
  return (
    <div className="on-dark flex h-full flex-col rounded-xl border border-ink bg-ink p-7 text-onink">
      <h2 className="text-3xl font-bold">{p.name}</h2>
      <p className="mt-2 text-onink-muted">{p.who}</p>
      <p className="mt-6 font-display text-2xl text-ember-soft">Pricing to be announced</p>
      <Points p={p} tick="text-ember-soft" />
      <ButtonLink to="/early-access" variant="light" className="mt-8">Join early access</ButtonLink>
    </div>
  );
}

const notifyField =
  "mt-2 block min-h-12 w-full rounded-md border border-ink/40 bg-white px-3.5 py-2.5 text-base text-ink placeholder:text-muted focus:border-ember";

function NotifyMe() {
  const [v, setV] = useState({ name: "", email: "" });
  const [errors, setErrors] = useState({});
  const [state, setState] = useState("idle");
  const set = (k) => (e) => setV((s) => ({ ...s, [k]: e.target.value }));

  async function submit(e) {
    e.preventDefault();
    const errs = {};
    if (!v.name.trim()) errs.name = "Please tell us your name.";
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v.email.trim())) errs.email = "Please enter a valid email address.";
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setState("sending");
    try {
      await api.priceAlerts.submit({ name: v.name.trim().slice(0, 100), email: v.email.trim().toLowerCase().slice(0, 254) });
      setState("done");
    } catch {
      setState("error");
    }
  }

  return (
    <section aria-labelledby="notify-h" className="border-t border-line">
      <Container className="grid gap-10 py-16 sm:py-20 lg:grid-cols-[0.9fr_1.1fr] lg:items-start">
        <div>
          <Eyebrow>Pricing to be announced</Eyebrow>
          <h2 id="notify-h" className="mt-4 text-3xl font-bold sm:text-5xl">Tell me when prices are announced</h2>
          <p className="mt-4 max-w-xl leading-relaxed text-muted">Leave your name and email and we will let you know once plans and prices are confirmed. We will only use your details for that, and nothing is charged.</p>
        </div>
        <div className="rounded-xl border border-ink/80 bg-card p-6 shadow-[0_18px_45px_-18px_rgba(10,10,10,0.35)] sm:p-8">
          {state === "done" ? (
            <div role="status">
              <h3 className="text-2xl font-bold">Thank you, we’ve saved your details.</h3>
              <p className="mt-2 leading-relaxed text-muted">We will get in touch when pricing is announced.</p>
            </div>
          ) : (
            <form onSubmit={submit} noValidate className="space-y-5">
              <div>
                <label htmlFor="pn-name" className="block text-[0.95rem] font-semibold">Name</label>
                <input id="pn-name" type="text" autoComplete="name" value={v.name} onChange={set("name")} className={notifyField} aria-invalid={errors.name ? "true" : undefined} aria-describedby={errors.name ? "pn-name-error" : undefined} />
                {errors.name && <p id="pn-name-error" className="mt-1.5 text-sm font-medium text-rose-ink"><span aria-hidden="true">✕ </span>{errors.name}</p>}
              </div>
              <div>
                <label htmlFor="pn-email" className="block text-[0.95rem] font-semibold">Email</label>
                <input id="pn-email" type="email" autoComplete="email" value={v.email} onChange={set("email")} className={notifyField} aria-invalid={errors.email ? "true" : undefined} aria-describedby={errors.email ? "pn-email-error" : undefined} />
                {errors.email && <p id="pn-email-error" className="mt-1.5 text-sm font-medium text-rose-ink"><span aria-hidden="true">✕ </span>{errors.email}</p>}
              </div>
              {state === "error" && <p role="alert" className="rounded-md bg-rose-soft px-4 py-3 font-medium text-rose-ink">We couldn’t save your details. Please try again.</p>}
              <button type="submit" disabled={state === "sending"} className="inline-flex min-h-12 w-full items-center justify-center rounded-md bg-ink px-6 py-3 text-base font-semibold text-white transition-colors hover:bg-ink/85 disabled:opacity-70 sm:w-auto">
                {state === "sending" ? "Sending…" : "Notify me"}
              </button>
            </form>
          )}
        </div>
      </Container>
    </section>
  );
}

export default function Pricing() {
  return (
    <>
      <PageHero image="/static/stock_london-tower-bridge-19e140-3.jpg" alt="A red double-decker bus crossing Tower Bridge" eyebrow="Plans" title="Three plans. Prices to be announced.">
        <p>We’re still sizing allowances with real bid teams. Join early access to see plans first and help set them.</p>
      </PageHero>

      <section>
        <Container className="py-16 sm:py-24">
          <ul className="grid gap-6 lg:grid-cols-3">
            {plans.map((p) => (
              <li key={p.name}>{p.featured ? <DarkPlan p={p} /> : <LightPlan p={p} />}</li>
            ))}
          </ul>
          <p className="mt-8 max-w-3xl leading-relaxed text-muted">What each plan includes is provisional and may change before plans are announced. Features described as planned on the <Link to="/trust" className="text-link font-semibold text-ember-deep">Trust &amp; security</Link> page are not available yet.</p>
        </Container>
      </section>

      <NotifyMe />

      <section className="border-t border-line bg-card">
        <Container className="grid gap-12 py-16 sm:py-24 lg:grid-cols-[0.8fr_1.2fr]">
          <div>
            <Eyebrow>Questions</Eyebrow>
            <h2 className="mt-4 text-3xl font-bold sm:text-5xl">About plans &amp; billing</h2>
          </div>
          <div className="divide-y divide-line border-y border-line">
            {faqs.map(([q, a]) => (
              <details key={q} className="group py-5">
                <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-4 text-lg font-semibold">
                  {q}
                  <span aria-hidden="true" className="font-mono text-xl text-ember-deep group-open:hidden">+</span>
                  <span aria-hidden="true" className="hidden font-mono text-xl text-ember-deep group-open:inline">−</span>
                </summary>
                <p className="mt-3 max-w-2xl leading-relaxed text-muted">{a}</p>
              </details>
            ))}
          </div>
        </Container>
      </section>
    </>
  );
}
