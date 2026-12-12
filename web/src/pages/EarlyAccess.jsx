import { useState } from "react";
import * as api from "../lib/api.js";
import { Container, Eyebrow } from "../components/ui.jsx";

const roles = ["Bid manager", "Bid writer", "Reviewer / director", "Business owner", "Other"];
const sizes = ["Just me", "2–10 people", "11–50 people", "51–250 people", "More than 250"];
const volumes = ["1–5 bids a year", "6–20 bids a year", "21–50 bids a year", "More than 50 bids a year"];

const fieldCls =
  "mt-2 block min-h-12 w-full rounded-md border border-ink/40 bg-card px-3.5 py-2.5 text-base text-ink placeholder:text-muted focus:border-ember";

function Field({ id, label, optional, error, children }) {
  return (
    <div>
      <label htmlFor={id} className="block text-[0.95rem] font-semibold">
        {label} {optional && <span className="font-normal text-muted">(optional)</span>}
      </label>
      {children}
      {error && (
        <p id={`${id}-error`} className="mt-1.5 text-sm font-medium text-rose-ink">
          <span aria-hidden="true">✕ </span>{error}
        </p>
      )}
    </div>
  );
}

export default function EarlyAccess() {
  const [values, setValues] = useState({ name: "", email: "", organisation: "", role: "", org_size: "", bids_per_year: "", message: "" });
  const [errors, setErrors] = useState({});
  const [state, setState] = useState("idle");

  const set = (k) => (e) => setValues((v) => ({ ...v, [k]: e.target.value }));
  const aria = (k) => (errors[k] ? { "aria-invalid": "true", "aria-describedby": `${k}-error` } : {});

  async function submit(e) {
    e.preventDefault();
    const errs = {};
    if (!values.name.trim()) errs.name = "Please tell us your name.";
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(values.email.trim())) errs.email = "Please enter a valid work email address.";
    if (!values.organisation.trim()) errs.organisation = "Please tell us your organisation.";
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setState("sending");
    try {
      await api.earlyAccess.submit({
          name: values.name.trim().slice(0, 100),
          email: values.email.trim().slice(0, 254),
          organisation: values.organisation.trim().slice(0, 150),
          role: values.role,
          org_size: values.org_size,
          bids_per_year: values.bids_per_year,
          message: values.message.trim().slice(0, 2000),
        });
      setState("done");
    } catch {
      setState("error");
    }
  }

  return (
    <section className="bg-grid">
      <Container className="grid gap-12 py-16 sm:py-24 lg:grid-cols-[0.9fr_1.1fr]">
        <div>
          <div className="rise"><Eyebrow>Early access</Eyebrow></div>
          <h1 className="rise rise-1 mt-4 text-5xl font-bold leading-[1.08] sm:text-7xl">Be first into the workspace.</h1>
          <p className="rise rise-2 mt-6 text-lg leading-relaxed text-muted">
            We’re preparing a core-workflow pilot for 2027. Tell us about your bid team and we’ll get in touch as places open.
          </p>
          <ul className="rise rise-3 mt-8 space-y-3 border-t border-ink pt-6">
            {["See the workspace before anyone else", "Help shape allowances and pricing", "Ask your security and data questions up front"].map((t) => (
              <li key={t} className="flex gap-3"><span aria-hidden="true" className="font-mono text-ember-deep">→</span>{t}</li>
            ))}
          </ul>
          <img src="/static/london-thames-aerial.jpg" alt="Aerial view of the River Thames at sunrise, with the Houses of Parliament on the right" loading="lazy" className="rise rise-4 mt-8 aspect-[3/2] w-full rounded-xl object-cover" />
        </div>

        <div id="contact" className="rise rise-2 rounded-xl border border-ink/80 bg-card p-6 shadow-[0_18px_45px_-18px_rgba(10,10,10,0.35)] sm:p-8">
          {state === "done" ? (
            <div role="status" className="py-6">
              <h2 className="text-3xl font-bold">Thank you, you’re on the list.</h2>
              <p className="mt-3 leading-relaxed text-muted">
                We’ve saved your details, {values.name.split(" ")[0]}. We’ll get in touch when early-access places open.
              </p>
            </div>
          ) : (
            <form onSubmit={submit} noValidate className="space-y-5">
              <div>
                <h2 className="text-2xl font-bold sm:text-3xl">Join early access or contact us</h2>
                <p className="mt-2 leading-relaxed text-muted">Fill in the form to join the list. For a question about BidSmith, security or plans, add it to the message box and we will reply to the email address you give.</p>
                <p className="mt-3 leading-relaxed text-muted">
                  Prefer to talk? Call Agent Smith —{" "}
                  <a href="tel:+442046464481" className="inline-flex min-h-11 items-center font-semibold text-ink underline underline-offset-4">+44 20 4646 4481</a>
                  , Monday–Friday, 10:00–18:00</p>
              </div>
              <div className="grid gap-5 sm:grid-cols-2">
                <Field id="name" label="Full name" error={errors.name}>
                  <input id="name" type="text" autoComplete="name" value={values.name} onChange={set("name")} className={fieldCls} {...aria("name")} />
                </Field>
                <Field id="email" label="Work email" error={errors.email}>
                  <input id="email" type="email" autoComplete="email" value={values.email} onChange={set("email")} className={fieldCls} {...aria("email")} />
                </Field>
              </div>
              <Field id="organisation" label="Organisation" error={errors.organisation}>
                <input id="organisation" type="text" autoComplete="organization" value={values.organisation} onChange={set("organisation")} className={fieldCls} {...aria("organisation")} />
              </Field>
              <div className="grid gap-5 sm:grid-cols-2">
                <Field id="role" label="Your role" optional>
                  <select id="role" value={values.role} onChange={set("role")} className={fieldCls}>
                    <option value="">Choose…</option>
                    {roles.map((r) => <option key={r}>{r}</option>)}
                  </select>
                </Field>
                <Field id="org_size" label="Organisation size" optional>
                  <select id="org_size" value={values.org_size} onChange={set("org_size")} className={fieldCls}>
                    <option value="">Choose…</option>
                    {sizes.map((r) => <option key={r}>{r}</option>)}
                  </select>
                </Field>
              </div>
              <Field id="bids_per_year" label="Tenders you respond to" optional>
                <select id="bids_per_year" value={values.bids_per_year} onChange={set("bids_per_year")} className={fieldCls}>
                  <option value="">Choose…</option>
                  {volumes.map((r) => <option key={r}>{r}</option>)}
                </select>
              </Field>
              <Field id="message" label="Anything we should know?" optional>
                <textarea id="message" rows={4} value={values.message} onChange={set("message")} className={fieldCls} />
              </Field>
              <p className="text-sm leading-relaxed text-muted">
                We’ll only use your details to contact you about BidSmith early access.
              </p>
              {state === "error" && (
                <p role="alert" className="rounded-md bg-rose-soft px-4 py-3 font-medium text-rose-ink">
                  Sorry, something went wrong and your details weren’t saved. Please try again in a moment.
                </p>
              )}
              <button
                type="submit"
                disabled={state === "sending"}
                className="inline-flex min-h-12 w-full items-center justify-center rounded-md bg-sky px-6 py-3 text-base font-bold text-ink transition-colors hover:bg-sky-hover disabled:opacity-60 sm:w-auto"
              >
                {state === "sending" ? "Sending…" : "Join early access"}
              </button>
            </form>
          )}
        </div>
      </Container>
    </section>
  );
}
