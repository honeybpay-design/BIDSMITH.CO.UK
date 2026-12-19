import { useState } from "react";
import * as api from "../lib/api.js";
import { Container, Eyebrow, PageHero } from "../components/ui.jsx";
import { Link } from "react-router";
import Check from "icon:check";

// Prices and Stripe price IDs mirror backend/billing.py PLANS (amounts in GBP).
// Annual billing saves 40%. Firm annual owner price is £10,728; the old
// Stripe price was £10,792.80, so Firm annual checkout is disabled
// (price_id null) until a £10,728 Stripe price is created. Do not re-enable
// with the old price ID.
const plans = [
  {
    key: "practice",
    name: "Practice",
    who: "One organisation, with a named bid lead and reviewer, running the workflow on live bids.",
    monthly: { price_id: "price_1TYTNCEh7wWCG5NnDcoX3gFZ", amount: 199 },
    annual: { price_id: "price_1Tn6xcEh7wWCG5Nn0UdZsZab", amount: 1432.8 },
    points: ["Assisted setup", "Evidence vault and cited drafting", "Review, approval and export", "Compliance tracker alerts"],
  },
  {
    key: "studio",
    name: "Studio",
    who: "Bid teams with a review workflow.",
    featured: true,
    monthly: { price_id: "price_1TYTN7Eh7wWCG5NnLTsbDqkc", amount: 499 },
    annual: { price_id: "price_1Tn71iEh7wWCG5NnqRu8EtWr", amount: 3592.8 },
    points: ["Everything in Practice", "Review workflow with named reviewers", "Evidence reuse across bids", "Larger usage allowances"],
  },
  {
    key: "firm",
    name: "Firm",
    who: "Larger organisations with specific needs.",
    monthly: { price_id: "price_1TYTN0Eh7wWCG5NnHYJqXwI3", amount: 1490 },
    annual: { price_id: null, amount: 10728 },
    points: ["Everything in Studio", "Custom retention periods", "Single sign-on, where required", "Isolation options and advanced support"],
  },
];

const faqs = [
  ["How do I buy a plan?", "Choose monthly or annual billing above and select Buy. If you are not signed in yet, we will take you through sign-up first. Payment itself happens on our hosted checkout page, and your plan starts once checkout completes."],
  ["What do usage limits cover?", "Plans set limits on things like seats, active bids, document pages that need text recognition (OCR), and AI usage. Your current plan and allowances are shown in your workspace once you subscribe."],
  ["Will prices include VAT?", "The checkout page shows the full amount payable, including any VAT or tax that applies, before you confirm payment."],
  ["Can I change or cancel my plan?", "Yes. After subscribing you can manage your subscription, including cancellation, from the billing portal in your workspace. Annual plans are billed once a year; monthly plans once a month."],
  ["Are there any success fees or card details held?", "No. No fee is tied to tenders won, and BidSmith does not store card numbers. Payments go through a hosted payment provider."],
  ["Is Firm available now?", "Yes — Firm can be bought above like the other plans. If you have specific needs such as custom retention or single sign-on, tell us in the early-access form and we will get in touch before you commit."],
];

const gbp = (n) =>
  n.toLocaleString("en-GB", { style: "currency", currency: "GBP", minimumFractionDigits: Number.isInteger(n) ? 0 : 2 });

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

function Price({ p, interval, className, mutedClassName }) {
  const price = p[interval];
  return (
    <p className={"mt-6 font-display text-3xl " + className}>
      {gbp(price.amount)}
      <span className={"text-base " + mutedClassName}> /{interval === "annual" ? "year" : "month"}</span>
      {interval === "annual" && (
        <span className={"mt-1 block font-sans text-sm " + mutedClassName}>
          Billed annually — equivalent to {gbp(price.amount / 12)}/month
        </span>
      )}
    </p>
  );
}

function BuyButton({ p, interval, busy, onBuy, className }) {
  const isBusy = busy === p.key;
  const unavailable = !p[interval].price_id;
  return (
    <button
      type="button"
      disabled={busy !== null || unavailable}
      onClick={() => onBuy(p)}
      className={
        "mt-8 inline-flex min-h-12 w-full items-center justify-center rounded-md px-6 py-3 text-base font-semibold transition-colors disabled:opacity-70 " +
        className
      }
    >
      {unavailable ? `${p.name} annual — contact us to buy` : isBusy ? "Opening checkout…" : `Buy ${p.name} ${interval === "annual" ? "annually" : "monthly"}`}
    </button>
  );
}

function LightPlan({ p, interval, busy, onBuy }) {
  return (
    <div className="flex h-full flex-col rounded-xl border border-line bg-card p-7">
      <h2 className="text-3xl font-bold">{p.name}</h2>
      <p className="mt-2 text-muted">{p.who}</p>
      <Price p={p} interval={interval} className="text-ember-deep" mutedClassName="text-muted" />
      <Points p={p} tick="text-moss" />
      <BuyButton p={p} interval={interval} busy={busy} onBuy={onBuy} className="bg-ink text-white hover:bg-ink/85" />
    </div>
  );
}

function DarkPlan({ p, interval, busy, onBuy }) {
  return (
    <div className="on-dark flex h-full flex-col rounded-xl border border-ink bg-ink p-7 text-onink">
      <h2 className="text-3xl font-bold">{p.name}</h2>
      <p className="mt-2 text-onink-muted">{p.who}</p>
      <Price p={p} interval={interval} className="text-ember-soft" mutedClassName="text-onink-muted" />
      <Points p={p} tick="text-ember-soft" />
      <BuyButton p={p} interval={interval} busy={busy} onBuy={onBuy} className="bg-white text-ink hover:bg-white/85" />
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
          <Eyebrow>Not ready yet?</Eyebrow>
          <h2 id="notify-h" className="mt-4 text-3xl font-bold sm:text-5xl">Hear about plan changes</h2>
          <p className="mt-4 max-w-xl leading-relaxed text-muted">Plans are available to buy above. If now is not the right time, leave your name and email and we will let you know about future plan or price changes. We will only use your details for that.</p>
        </div>
        <div className="rounded-xl border border-ink/80 bg-card p-6 shadow-[0_18px_45px_-18px_rgba(10,10,10,0.35)] sm:p-8">
          {state === "done" ? (
            <div role="status">
              <h3 className="text-2xl font-bold">Thank you, we’ve saved your details.</h3>
              <p className="mt-2 leading-relaxed text-muted">We will get in touch about future plan or price changes.</p>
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
  const [interval, setInterval] = useState("monthly");
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState("");

  async function buy(p) {
    setError("");
    setBusy(p.key);
    try {
      const res = await api.billing.checkout(p[interval].price_id);
      if (res?.url) {
        window.location.href = res.url;
        return;
      }
      setError("Checkout did not return a payment link. Please try again.");
    } catch (e) {
      if (e?.status === 401 || e?.status === 403) {
        // Not signed in yet: sign up first, then come back and choose a plan.
        api.auth.startSignUp();
        return;
      }
      const detail = typeof e?.body?.detail === "string" ? e.body.detail : "";
      setError(detail || "We couldn’t open checkout. Please try again.");
    }
    setBusy(null);
  }

  const toggleBtn = (value) =>
    "min-h-11 rounded-md px-5 py-2.5 text-base font-semibold transition-colors " +
    (interval === value ? "bg-ink text-white" : "text-ink hover:bg-ink/10");

  return (
    <>
      <PageHero image="/static/stock_london-tower-bridge-19e140-3.jpg" alt="A red double-decker bus crossing Tower Bridge" eyebrow="Plans" title="Three plans. Monthly or annual.">
        <p>Practice £199/month, Studio £499/month, Firm £1,490/month — or save up to 40% billed annually. Choose a plan below to buy; if you are not signed in yet, we will take you through sign-up first.</p>
      </PageHero>

      <section>
        <Container className="py-16 sm:py-24">
          <div className="mb-10 flex flex-wrap items-center gap-4">
            <div role="group" aria-label="Billing period" className="inline-flex rounded-lg border border-line bg-card p-1">
              <button type="button" aria-pressed={interval === "monthly"} onClick={() => setInterval("monthly")} className={toggleBtn("monthly")}>
                Monthly
              </button>
              <button type="button" aria-pressed={interval === "annual"} onClick={() => setInterval("annual")} className={toggleBtn("annual")}>
                Annual — save up to 40%
              </button>
            </div>
            <p className="text-muted">Payment is taken on our hosted checkout page. BidSmith does not store card numbers.</p>
          </div>

          {error && (
            <p role="alert" className="mb-8 rounded-md bg-rose-soft px-4 py-3 font-medium text-rose-ink">
              {error}
            </p>
          )}

          <ul className="grid gap-6 lg:grid-cols-3">
            {plans.map((p) => (
              <li key={p.key}>
                {p.featured ? (
                  <DarkPlan p={p} interval={interval} busy={busy} onBuy={buy} />
                ) : (
                  <LightPlan p={p} interval={interval} busy={busy} onBuy={buy} />
                )}
              </li>
            ))}
          </ul>
          <p className="mt-8 max-w-3xl leading-relaxed text-muted">
            Annual plans are billed once a year and monthly plans once a month; the checkout page shows the full amount payable, including any VAT or tax that applies, before you confirm. After subscribing you can manage or cancel your subscription from the billing portal in your workspace. See the{" "}
            <Link to="/trust" className="text-link font-semibold text-ember-deep">Trust &amp; security</Link> page for how your data is handled.
          </p>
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
