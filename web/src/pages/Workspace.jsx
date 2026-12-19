import { useCallback, useEffect, useState } from "react";
import * as api from "../lib/api.js";
import EvidenceReview from "./EvidenceReview.tsx";
import TrustFeatures from "./TrustFeatures.jsx";
import BidTools from "./BidTools.jsx";
import { Link } from "react-router";
import { Logo, Words } from "../components/ui.jsx";
import SiteFooter from "../components/SiteFooter.jsx";
import Users from "icon:users";
import UserPlus from "icon:user-plus";
import LayoutDashboard from "icon:layout-dashboard";
import ShieldCheck from "icon:shield-check";
import CheckCircle from "icon:circle-check";
import Circle from "icon:circle";
import Trash from "icon:trash-2";
import LogOut from "icon:log-out";
import Briefcase from "icon:briefcase";
import CalendarClock from "icon:calendar-clock";
import ArrowLeft from "icon:arrow-left";
import Plus from "icon:plus";
import Send from "icon:send";
import Settings2 from "icon:settings";
import UserCog from "icon:user-cog";
import Bell from "icon:bell";

const ROLES = [
  ["Owner", "Membership and billing"],
  ["Bid Manager", "Creates and manages bids"],
  ["Writer", "Drafts answers"],
  ["Reviewer", "Approves exact versions"],
  ["Viewer", "Authorised read-only access"],
];

const fieldCls =
  "mt-2 block min-h-12 w-full rounded-md border border-ink/40 bg-white px-3.5 py-2.5 text-base text-ink placeholder:text-muted focus:border-ember";

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

/* Day / month / year pickers in English, so the closing date reads the same whatever language the visitor's browser uses. Value is YYYY-MM-DD or "". */
function DateSelect({ id, value, onChange }) {
  const [y = "", m = "", d = ""] = value ? value.split("-") : [];
  const thisYear = new Date().getFullYear();
  const years = Array.from({ length: 8 }, (_, i) => String(thisYear + i));
  const update = (ny, nm, nd) => {
    if (!ny && !nm && !nd) return onChange("");
    const yy = ny || String(thisYear);
    const mm = nm || "01";
    const maxDay = new Date(Number(yy), Number(mm), 0).getDate();
    const dd = String(Math.min(Number(nd || "1"), maxDay)).padStart(2, "0");
    onChange(`${yy}-${mm}-${dd}`);
  };
  return (
    <div className="grid grid-cols-[1fr_2fr_1.3fr] gap-2" role="group" aria-label="Closing date">
      <select id={id} aria-label="Day" value={d} onChange={(e) => update(y, m, e.target.value)} className={fieldCls}>
        <option value="">Day</option>
        {Array.from({ length: 31 }, (_, i) => String(i + 1).padStart(2, "0")).map((x) => <option key={x} value={x}>{Number(x)}</option>)}
      </select>
      <select aria-label="Month" value={m} onChange={(e) => update(y, e.target.value, d)} className={fieldCls}>
        <option value="">Month</option>
        {MONTHS.map((n, i) => <option key={n} value={String(i + 1).padStart(2, "0")}>{n}</option>)}
      </select>
      <select aria-label="Year" value={y} onChange={(e) => update(e.target.value, m, d)} className={fieldCls}>
        <option value="">Year</option>
        {years.map((x) => <option key={x}>{x}</option>)}
      </select>
    </div>
  );
}

function Field({ id, label, error, children }) {
  return (
    <div>
      <label htmlFor={id} className="block text-[0.95rem] font-semibold">{label}</label>
      {children}
      {error && <p id={`${id}-error`} className="mt-1.5 text-sm font-medium text-rose-ink"><span aria-hidden="true">✕ </span>{error}</p>}
    </div>
  );
}

const primaryBtn =
  "inline-flex min-h-12 w-full items-center justify-center gap-2 rounded-md bg-sky px-6 py-3 text-base font-semibold text-ink transition-colors hover:bg-sky-hover disabled:opacity-70";

function AuthPanel({ onDone }) {
  const [mode, setMode] = useState("signin");
  const [v, setV] = useState({ name: "", organisation: "", email: "", password: "" });
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setV((s) => ({ ...s, [k]: e.target.value }));
  const aria = (k) => (errors[k] ? { "aria-invalid": "true", "aria-describedby": `${k}-error` } : {});

  async function submit(e) {
    e.preventDefault();
    const errs = {};
    if (mode === "signup" && !v.name.trim()) errs.name = "Please tell us your name.";
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v.email.trim())) errs.email = "Please enter a valid email address.";
    if (mode === "signup" && v.password.length < 8) errs.password = "Use at least 8 characters.";
    if (mode === "signin" && !v.password) errs.password = "Please enter your password.";
    setErrors(errs);
    if (Object.keys(errs).length) return;
    setBusy(true);
    try {
      if (mode === "signup") {
        await api.auth.signUp({ email: v.email.trim(), password: v.password, name: v.name.trim().slice(0, 100), organisation: v.organisation.trim().slice(0, 150) });
      } else {
        await api.auth.signIn(v.email.trim(), v.password);
      }
      onDone();
    } catch (err) {
      const taken = err?.emailTaken;
      setErrors({
        form:
          mode === "signup"
            ? taken
              ? "That email already has a workspace. Try signing in instead."
              : "We couldn’t create your workspace. Please check your details and try again."
            : "That email and password don’t match. Please try again.",
      });
    } finally {
      setBusy(false);
    }
  }

  if (api.usingApi) {
    return (
      <div className="rounded-xl border border-line bg-white p-6 text-ink shadow-[0_18px_40px_-24px_rgba(10,10,10,0.45)] sm:p-8">
        <h2 className="text-2xl font-bold">{mode === "signup" ? "Create your BidSmith account" : "Sign in to your workspace"}</h2>
        <p className="mt-3 leading-relaxed text-muted">Use your BidSmith customer account. Microsoft securely handles your password and email verification; BidSmith never receives your password.</p>
        <div role="tablist" aria-label="Workspace access" className="mt-6 flex border-b border-line">
          {["signin", "signup"].map((m) => (
            <button
              key={m}
              type="button"
              role="tab"
              aria-selected={mode === m}
              onClick={() => setMode(m)}
              className={`min-h-12 flex-1 border-b-4 px-3 text-base font-semibold transition-colors ${mode === m ? "border-sky text-ink" : "border-transparent text-muted hover:text-ink"}`}
            >
              {m === "signin" ? "Sign in" : "Create account"}
            </button>
          ))}
        </div>
        {mode === "signup" && (
          <div className="mt-5">
            <Field id="ws-org" label="Organisation name (optional)">
              <input
                id="ws-org"
                autoComplete="organization"
                maxLength={150}
                value={v.organisation}
                onChange={set("organisation")}
                className={fieldCls}
              />
            </Field>
            <p className="mt-2 text-sm text-muted">You will enter your name, email address and password on Microsoft's secure sign-up page.</p>
          </div>
        )}
        <button
          type="button"
          onClick={() => mode === "signup" ? api.auth.startSignUp(v.organisation) : api.auth.startSignIn()}
          className={`${primaryBtn} mt-6`}
        >
          {mode === "signup" ? "Continue to create account" : "Continue to sign in"}
        </button>
      </div>
    );
  }

  const tab = (m, label) => (
    <button
      type="button"
      role="tab"
      aria-selected={mode === m}
      onClick={() => { setMode(m); setErrors({}); }}
      className={`min-h-12 flex-1 border-b-4 px-3 text-base font-semibold transition-colors ${mode === m ? "border-sky text-ink" : "border-transparent text-muted hover:text-ink"}`}
    >
      {label}
    </button>
  );

  return (
    <div className="rounded-xl border border-line bg-white p-6 text-ink shadow-[0_18px_40px_-24px_rgba(10,10,10,0.45)] sm:p-8">
      <p className="mb-5 rounded-md border border-line bg-skywash px-3.5 py-3 text-sm leading-relaxed text-ink"><strong>Preview sign-in only.</strong> This temporary form is for trying the workspace and is not a secure production sign-in. Do not use a real password or enter confidential information. It will be replaced with managed organisation sign-in before the pilot.</p>
      <div role="tablist" aria-label="Workspace access" className="flex border-b border-line">
        {tab("signin", "Sign in")}
        {tab("signup", "Create workspace")}
      </div>
      <form onSubmit={submit} noValidate className="mt-6 space-y-5">
        {mode === "signup" && (
          <>
            <Field id="ws-name" label="Your name" error={errors.name}>
              <input id="ws-name" autoComplete="name" value={v.name} onChange={set("name")} className={fieldCls} {...aria("name")} />
            </Field>
            <Field id="ws-org" label="Organisation (optional)">
              <input id="ws-org" autoComplete="organization" value={v.organisation} onChange={set("organisation")} className={fieldCls} />
            </Field>
          </>
        )}
        <Field id="ws-email" label="Email address" error={errors.email}>
          <input id="ws-email" type="email" autoComplete="email" value={v.email} onChange={set("email")} className={fieldCls} {...aria("email")} />
        </Field>
        <Field id="ws-pass" label={mode === "signup" ? "Choose a password (8+ characters)" : "Password"} error={errors.password}>
          <input
            id="ws-pass"
            type="password"
            autoComplete={mode === "signup" ? "new-password" : "current-password"}
            value={v.password}
            onChange={set("password")}
            className={fieldCls}
            {...aria("password")}
          />
        </Field>
        {errors.form && <p role="alert" className="rounded-md bg-rose-soft px-3.5 py-3 text-sm font-medium text-rose-ink">{errors.form}</p>}
        <button type="submit" disabled={busy} className={primaryBtn}>
          {busy ? "One moment…" : mode === "signup" ? "Create my workspace" : "Sign in"}
        </button>
      </form>
    </div>
  );
}


const STATUSES = ["Considering", "Drafting", "In review", "Submitted", "Awarded", "Not awarded"];
const ACTIVE = ["Considering", "Drafting", "In review"];
const statusCls = {
  Considering: "bg-card text-ink border border-line",
  Drafting: "bg-skywash text-ember-deep",
  "In review": "bg-sky text-ink",
  Submitted: "bg-ink text-onink",
  Awarded: "bg-white text-moss border-2 border-moss",
  "Not awarded": "bg-rose-soft text-rose-ink",
};

function StatusBadge({ status }) {
  return <span className={`inline-flex rounded-full px-3 py-1 text-sm font-semibold ${statusCls[status] || statusCls.Considering}`}>{status}</span>;
}

const fmtDate = (d) => (d ? new Date(d).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }) : "No deadline");
const daysTo = (d) => (d ? Math.ceil((new Date(d).getTime() - Date.now()) / 86400000) : null);
function dueText(d) {
  const n = daysTo(d);
  if (n === null) return "No deadline set";
  if (n < 0) return `Deadline passed ${-n} day${n === -1 ? "" : "s"} ago`;
  if (n === 0) return "Due today";
  return `${n} day${n === 1 ? "" : "s"} left`;
}

function Card({ className = "", children, ...rest }) {
  return <section className={`rounded-xl border border-line bg-white p-5 sm:p-6 ${className}`} {...rest}>{children}</section>;
}

function Stat({ icon: Icon, label, value, note }) {
  return (
    <div className="card-lift rounded-xl border border-line bg-white p-5">
      <div className="flex items-center gap-3 text-ember-deep"><Icon width={22} height={22} /><p className="text-sm font-semibold uppercase tracking-wider">{label}</p></div>
      <p className="mt-3 font-display text-5xl font-bold text-ink">{value}</p>
      <p className="mt-1 text-sm text-muted">{note}</p>
    </div>
  );
}

function Overview({ user, team, bids, go }) {
  const [closing, setClosing] = useState(null);
  useEffect(() => {
    let alive = true;
    api.opportunities.list("", 0, 100)
      .then((r) => {
        if (!alive) return;
        const soon = (r.items ?? [])
          .filter((t) => t.deadline && daysTo(t.deadline) !== null && daysTo(t.deadline) >= 0)
          .sort((a, b) => new Date(a.deadline) - new Date(b.deadline))
          .slice(0, 5);
        setClosing(soon);
      })
      .catch(() => { if (alive) setClosing([]); });
    return () => { alive = false; };
  }, []);
  const active = bids.filter((b) => ACTIVE.includes(b.status));
  const soon = bids
    .filter((b) => ACTIVE.includes(b.status) && b.deadline && daysTo(b.deadline) !== null && daysTo(b.deadline) >= 0)
    .sort((a, b) => new Date(a.deadline) - new Date(b.deadline));
  const within14 = soon.filter((b) => daysTo(b.deadline) <= 14).length;
  const submitted = bids.filter((b) => b.status === "Submitted").length;
  const reviewers = team.filter((m) => m.role === "Reviewer").length;
  const max = Math.max(1, ...STATUSES.map((s) => bids.filter((b) => b.status === s).length));
  const steps = [
    ["Create your workspace", true, null],
    ["Add your bid team", team.length > 0, ["Add team members", "team"]],
    ["Assign a reviewer who can approve exports", reviewers > 0, ["Choose a reviewer", "team"]],
    ["Track your first bid", bids.length > 0, ["Add a bid", "bids"]],
    ["Upload your first tender pack", false, ["Arrives with the pilot", null]],
  ];
  return (
    <div className="space-y-6">
      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
        <Stat icon={Briefcase} label="Bids in progress" value={active.length} note="considering, drafting or in review" />
        <Stat icon={CalendarClock} label="Due in 14 days" value={within14} note="open bids with a close date soon" />
        <Stat icon={Send} label="Submitted" value={submitted} note="marked as submitted by your team" />
        <Stat icon={Users} label="Team" value={team.length + 1} note="including you" />
      </div>

      <div className="grid gap-6 xl:grid-cols-[1.2fr_0.8fr]">
        <Card aria-labelledby="up-h">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 id="up-h" className="text-2xl font-bold">Next deadlines</h2>
            <button type="button" onClick={() => go("bids")} className="text-link min-h-11 font-semibold text-ember-deep">See all bids</button>
          </div>
          {soon.length === 0 ? (
            <p className="mt-4 rounded-md bg-card px-4 py-4 text-muted">No upcoming deadlines yet. Add a bid with a close date and it will appear here.</p>
          ) : (
            <ul className="mt-3 divide-y divide-line">
              {soon.slice(0, 5).map((b) => (
                <li key={b.id} className="flex flex-wrap items-center justify-between gap-3 py-3.5">
                  <div className="min-w-0">
                    <p className="truncate font-semibold">{b.title}</p>
                    <p className="truncate text-sm text-muted">{b.buyer || "Buyer not set"} · {fmtDate(b.deadline)}</p>
                  </div>
                  <span className={`rounded-full px-3 py-1 text-sm font-semibold ${daysTo(b.deadline) <= 7 ? "bg-rose-soft text-rose-ink" : "bg-card text-ink"}`}>{dueText(b.deadline)}</span>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card aria-labelledby="pipe-h">
          <h2 id="pipe-h" className="text-2xl font-bold">Where your bids are</h2>
          <ul className="mt-4 space-y-3">
            {STATUSES.map((st) => {
              const n = bids.filter((b) => b.status === st).length;
              return (
                <li key={st}>
                  <div className="flex items-center justify-between text-sm font-semibold"><span>{st}</span><span>{n}</span></div>
                  <div className="mt-1 h-3 overflow-hidden rounded-full bg-card"><div className="h-full rounded-full bg-sky transition-all duration-700" style={{ width: `${(n / max) * 100}%` }} /></div>
                </li>
              );
            })}
          </ul>
        </Card>
      </div>


      <Card aria-labelledby="closing-h">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="closing-h" className="text-2xl font-bold">Tenders closing soon</h2>
          <button type="button" onClick={() => go("tenders")} className="text-link min-h-11 font-semibold text-ember-deep">Search all tenders</button>
        </div>
        {closing === null ? (
          <p className="mt-4 rounded-md bg-card px-4 py-4 text-muted" role="status">Loading live tenders…</p>
        ) : closing.length === 0 ? (
          <p className="mt-4 rounded-md bg-card px-4 py-4 text-muted">No closing dates in the latest notices. Search tenders to find opportunities.</p>
        ) : (
          <ul className="mt-3 divide-y divide-line">
            {closing.map((t) => (
              <li key={t.ocid + t.release_id} className="flex flex-wrap items-center justify-between gap-3 py-3.5">
                <div className="min-w-0">
                  <p className="truncate font-semibold">{t.title}</p>
                  <p className="truncate text-sm text-muted">{t.buyer || "Buyer not stated"} · closes {fmtDate(t.deadline)}</p>
                </div>
                <span className={`rounded-full px-3 py-1 text-sm font-semibold ${daysTo(t.deadline) <= 7 ? "bg-rose-soft text-rose-ink" : "bg-card text-ink"}`}>{dueText(t.deadline)}</span>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card aria-labelledby="start-h">
        <h2 id="start-h" className="text-2xl font-bold">Getting started</h2>
        <ol className="mt-3 divide-y divide-line">
          {steps.map(([t, done, action]) => (
            <li key={t} className="flex flex-wrap items-center justify-between gap-3 py-3.5">
              <span className="flex items-center gap-3">
                {done ? <CheckCircle width={24} height={24} className="text-moss" /> : <Circle width={24} height={24} className="text-muted" />}
                <span className="font-medium">{t}<span className="sr-only">{done ? " (done)" : " (to do)"}</span></span>
              </span>
              {!done && action && (action[1] ? (
                <button type="button" onClick={() => go(action[1])} className="btn-fx inline-flex min-h-11 items-center rounded-md bg-ink px-4 text-sm font-semibold text-onink">{action[0]}</button>
              ) : (
                <span className="rounded-full bg-card px-3 py-1 text-sm font-medium text-muted">{action[0]}</span>
              ))}
            </li>
          ))}
        </ol>
      </Card>
      <p className="text-sm text-muted">Signed in as {user.email}. Your workspace is private to you and the people you add. Bid status is updated by your team; BidSmith does not submit anything on your behalf.</p>
    </div>
  );
}

function Bids({ user, team, bids, reload }) {
  const [v, setV] = useState({ title: "", buyer: "", deadline: "", status: "Considering", lead: "" });
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [confirmId, setConfirmId] = useState(null);
  const [filter, setFilter] = useState("All");
  const set = (k) => (e) => setV((s) => ({ ...s, [k]: e.target.value }));
  const people = [user.name || user.email, ...team.map((m) => m.name)];

  async function add(e) {
    e.preventDefault();
    const errs = {};
    if (!v.title.trim()) errs.title = "Please give the bid a name.";
    setErrors(errs);
    setNotice("");
    if (Object.keys(errs).length) return;
    setBusy(true);
    try {
      await api.bids.create({ title: v.title.trim().slice(0, 200), buyer: v.buyer.trim().slice(0, 200), deadline: v.deadline ? `${v.deadline}T12:00:00.000Z` : "", status: v.status, lead: v.lead });
      setNotice(`"${v.title.trim()}" has been added.`);
      setV({ title: "", buyer: "", deadline: "", status: "Considering", lead: v.lead });
      await reload();
    } catch {
      setErrors({ form: "We couldn’t save that bid. Please try again." });
    } finally {
      setBusy(false);
    }
  }

  async function patch(b, data) {
    try {
      await api.bids.update(b.id, data);
      await reload();
    } catch {
      setErrors({ form: "We couldn’t update that bid. Please try again." });
    }
  }

  async function remove(b) {
    try {
      await api.bids.remove(b.id);
      setConfirmId(null);
      setNotice(`"${b.title}" has been removed.`);
      await reload();
    } catch {
      setErrors({ form: "We couldn’t remove that bid. Please try again." });
    }
  }

  const shown = bids.filter((b) => filter === "All" || b.status === filter);

  return (
    <div className="grid gap-6 xl:grid-cols-[0.8fr_1.2fr] xl:items-start">
      <Card aria-labelledby="addbid-h">
        <h2 id="addbid-h" className="flex items-center gap-3 text-2xl font-bold"><Plus width={26} height={26} className="text-ember-deep" /> Add a bid</h2>
        <form onSubmit={add} noValidate className="mt-5 space-y-5">
          <Field id="b-title" label="Bid name" error={errors.title}>
            <input id="b-title" value={v.title} onChange={set("title")} className={fieldCls} aria-invalid={errors.title ? "true" : undefined} aria-describedby={errors.title ? "b-title-error" : undefined} />
          </Field>
          <Field id="b-buyer" label="Buyer (optional)">
            <input id="b-buyer" value={v.buyer} onChange={set("buyer")} className={fieldCls} />
          </Field>
          <Field id="b-deadline" label="Closing date (optional)">
            <DateSelect id="b-deadline" value={v.deadline} onChange={(d) => setV((o) => ({ ...o, deadline: d }))} />
          </Field>
          <Field id="b-status" label="Status">
            <select id="b-status" value={v.status} onChange={set("status")} className={fieldCls}>
              {STATUSES.map((s) => <option key={s}>{s}</option>)}
            </select>
          </Field>
          <Field id="b-lead" label="Bid lead (optional)">
            <select id="b-lead" value={v.lead} onChange={set("lead")} className={fieldCls}>
              <option value="">Not assigned</option>
              {people.map((p) => <option key={p}>{p}</option>)}
            </select>
          </Field>
          {errors.form && <p role="alert" className="rounded-md bg-rose-soft px-3.5 py-3 text-sm font-medium text-rose-ink">{errors.form}</p>}
          <button type="submit" disabled={busy} className={primaryBtn}>{busy ? "Saving…" : "Save bid"}</button>
          <p className="text-sm text-muted">This is your own bid tracker. Every bid you add is saved to your workspace.</p>
        </form>
      </Card>

      <Card aria-labelledby="bids-h">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="bids-h" className="text-2xl font-bold">Your bids <span className="font-medium text-muted">({bids.length})</span></h2>
          <div>
            <label htmlFor="b-filter" className="sr-only">Show bids with status</label>
            <select id="b-filter" value={filter} onChange={(e) => setFilter(e.target.value)} className="min-h-11 rounded-md border border-ink/40 bg-white px-3 text-sm font-medium text-ink">
              <option>All</option>
              {STATUSES.map((s) => <option key={s}>{s}</option>)}
            </select>
          </div>
        </div>
        <p role="status" className="mt-2 min-h-6 text-sm font-medium text-moss">{notice}</p>
        {shown.length === 0 ? (
          <p className="mt-2 rounded-md bg-card px-4 py-4 text-muted">{bids.length === 0 ? "No bids yet. Add your first one on the left." : "No bids with that status."}</p>
        ) : (
          <ul className="mt-1 divide-y divide-line">
            {shown.map((b) => (
              <li key={b.id} className="py-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="font-semibold">{b.title}</p>
                    <p className="text-sm text-muted">{b.buyer || "Buyer not set"} · {fmtDate(b.deadline)}{ACTIVE.includes(b.status) && b.deadline ? ` · ${dueText(b.deadline)}` : ""}</p>
                    {b.lead && <p className="text-sm text-muted">Lead: {b.lead}</p>}
                  </div>
                  <StatusBadge status={b.status} />
                </div>
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  <label htmlFor={`st-${b.id}`} className="sr-only">Status for {b.title}</label>
                  <select id={`st-${b.id}`} value={b.status} onChange={(e) => patch(b, { status: e.target.value })} className="min-h-11 rounded-md border border-ink/40 bg-white px-3 text-sm font-medium text-ink">
                    {STATUSES.map((s) => <option key={s}>{s}</option>)}
                  </select>
                  {confirmId === b.id ? (
                    <>
                      <button type="button" onClick={() => remove(b)} className="min-h-11 rounded-md bg-rose-ink px-4 text-sm font-semibold text-white">Remove {b.title}</button>
                      <button type="button" onClick={() => setConfirmId(null)} className="min-h-11 rounded-md border border-ink/40 px-4 text-sm font-semibold">Keep</button>
                    </>
                  ) : (
                    <button type="button" onClick={() => setConfirmId(b.id)} className="inline-flex min-h-11 items-center gap-2 rounded-md border border-ink/40 px-3 text-sm font-semibold hover:bg-card">
                      <Trash width={16} height={16} /> Remove<span className="sr-only"> {b.title}</span>
                    </button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}


function TenderSearch({ bids, reload, go }) {
  const [q, setQ] = useState("");
  const [items, setItems] = useState(null);
  const [busy, setBusy] = useState(false);
  const [saving, setSaving] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const savedTitles = new Set(bids.map((b) => b.title.trim().toLowerCase()));

  const search = useCallback(async (query) => {
    setBusy(true); setError("");
    try {
      const r = await api.opportunities.list(query.trim(), 0, 25);
      setItems(r.items ?? []);
    } catch {
      setError("We couldn’t load tenders just now. Please try again.");
      setItems([]);
    } finally { setBusy(false); }
  }, []);

  useEffect(() => { search(""); }, [search]);

  async function saveAsBid(t) {
    const key = t.ocid + t.release_id;
    setSaving(key); setError(""); setNotice("");
    try {
      const deadline = t.deadline && !Number.isNaN(Date.parse(t.deadline)) ? new Date(t.deadline).toISOString() : "";
      await api.bids.create({ title: (t.title || "Untitled tender").slice(0, 200), buyer: (t.buyer || "").slice(0, 200), deadline, status: "Considering", lead: "" });
      setNotice(`"${t.title}" saved to your bids.`);
      await reload();
    } catch {
      setError("We couldn’t save that tender as a bid. Please try again.");
    } finally { setSaving(""); }
  }

  return (
    <Card aria-labelledby="tenders-h">
      <h2 id="tenders-h" className="text-2xl font-bold">Find a tender</h2>
      <p className="mt-2 text-muted">Live UK notices from Find a Tender, synced daily into BidSmith. Save one as a bid to track it in your workspace.</p>
      <form className="mt-5 flex flex-wrap gap-3" onSubmit={(e) => { e.preventDefault(); search(q); }}>
        <label htmlFor="t-q" className="sr-only">Search tenders by keyword or buyer</label>
        <input id="t-q" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Keyword or buyer, e.g. cleaning, NHS, council" className={fieldCls + " mt-0 min-w-64 flex-1"} />
        <button type="submit" disabled={busy} className="inline-flex min-h-12 items-center justify-center rounded-md bg-sky px-6 font-semibold text-ink transition-colors hover:bg-sky-hover disabled:opacity-70">{busy ? "Searching…" : "Search"}</button>
      </form>
      {error && <p role="alert" className="mt-4 rounded-md bg-rose-soft px-4 py-3 font-medium text-rose-ink">{error}</p>}
      <p role="status" className="mt-3 min-h-6 text-sm font-medium text-moss">{notice}{notice && <> <button type="button" onClick={() => go("bids")} className="text-link font-semibold text-ember-deep">View your bids</button></>}</p>
      {busy && items === null ? (
        <p className="mt-2 rounded-md bg-card px-4 py-4 text-muted" role="status">Loading tenders…</p>
      ) : items && items.length === 0 ? (
        <p className="mt-2 rounded-md bg-card px-4 py-4 text-muted">No tenders matched. Try a different keyword.</p>
      ) : (
        <ul className="mt-1 divide-y divide-line">
          {(items ?? []).map((t) => {
            const key = t.ocid + t.release_id;
            const already = savedTitles.has((t.title || "").trim().toLowerCase());
            return (
              <li key={key} className="py-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <p className="font-semibold">{t.title}</p>
                    <p className="text-sm text-muted">{t.buyer || "Buyer not stated"}{t.category ? ` · ${t.category}` : ""} · Published {fmtDate(t.published_at)}</p>
                    <p className="text-sm text-muted">{t.deadline ? `Closes ${fmtDate(t.deadline)} · ${dueText(t.deadline)}` : "Closing date not stated"}</p>
                  </div>
                  <button type="button" disabled={already || saving === key} onClick={() => saveAsBid(t)} className="inline-flex min-h-11 shrink-0 items-center gap-2 rounded-md bg-ink px-4 text-sm font-semibold text-onink disabled:opacity-60">
                    {already ? "Saved" : saving === key ? "Saving…" : "Save as bid"}
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}

function Team({ user, team, reload }) {
  const [v, setV] = useState({ name: "", email: "", role: "Writer" });
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [confirmId, setConfirmId] = useState(null);
  const set = (k) => (e) => setV((s) => ({ ...s, [k]: e.target.value }));

  async function add(e) {
    e.preventDefault();
    const errs = {};
    if (!v.name.trim()) errs.name = "Please enter their name.";
    const email = v.email.trim().toLowerCase();
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) errs.email = "Please enter a valid email address.";
    else if (email === user.email.toLowerCase() || team.some((m) => m.email.toLowerCase() === email)) errs.email = "That person is already on your team.";
    setErrors(errs);
    setNotice("");
    if (Object.keys(errs).length) return;
    setBusy(true);
    try {
      await api.team.create({ name: v.name.trim().slice(0, 100), email: email.slice(0, 254), role: v.role });
      setNotice(`${v.name.trim()} has been added to your team.`);
      setV({ name: "", email: "", role: v.role });
      await reload();
    } catch {
      setErrors({ form: "We couldn’t add that person. Please try again." });
    } finally {
      setBusy(false);
    }
  }

  async function changeRole(m, role) {
    try {
      await api.team.update(m.id, { role });
      await reload();
    } catch {
      setNotice("");
      setErrors({ form: "We couldn’t change that role. Please try again." });
    }
  }

  async function remove(m) {
    try {
      await api.team.remove(m.id);
      setConfirmId(null);
      setNotice(`${m.name} has been removed from your team.`);
      await reload();
    } catch {
      setErrors({ form: "We couldn’t remove that person. Please try again." });
    }
  }

  return (
    <div className="grid gap-8 lg:grid-cols-[0.8fr_1.2fr] lg:items-start">
      <section aria-labelledby="add-h" className="rounded-xl border border-line bg-white p-6">
        <h2 id="add-h" className="flex items-center gap-3 text-2xl font-bold"><UserPlus width={26} height={26} className="text-ember-deep" /> Add a team member</h2>
        <form onSubmit={add} noValidate className="mt-5 space-y-5">
          <Field id="tm-name" label="Full name" error={errors.name}>
            <input id="tm-name" autoComplete="off" value={v.name} onChange={set("name")} className={fieldCls} aria-invalid={errors.name ? "true" : undefined} aria-describedby={errors.name ? "tm-name-error" : undefined} />
          </Field>
          <Field id="tm-email" label="Work email" error={errors.email}>
            <input id="tm-email" type="email" autoComplete="off" value={v.email} onChange={set("email")} className={fieldCls} aria-invalid={errors.email ? "true" : undefined} aria-describedby={errors.email ? "tm-email-error" : undefined} />
          </Field>
          <Field id="tm-role" label="Role">
            <select id="tm-role" value={v.role} onChange={set("role")} className={fieldCls}>
              {ROLES.map(([r, d]) => <option key={r} value={r}>{r} — {d}</option>)}
            </select>
          </Field>
          {errors.form && <p role="alert" className="rounded-md bg-rose-soft px-3.5 py-3 text-sm font-medium text-rose-ink">{errors.form}</p>}
          <button type="submit" disabled={busy} className={primaryBtn}>{busy ? "Adding…" : "Add to team"}</button>
          <p className="text-sm text-muted">Directory only: adding someone does not invite them or grant access. Role labels are not permissions in this foundation.</p>
        </form>
      </section>

      <section aria-labelledby="team-h" className="rounded-xl border border-line bg-white p-6">
        <h2 id="team-h" className="text-2xl font-bold">Your team <span className="font-medium text-muted">({team.length + 1})</span></h2>
        <p role="status" className="mt-2 min-h-6 text-sm font-medium text-moss">{notice}</p>
        <ul className="mt-2 divide-y divide-line">
          <li className="flex flex-wrap items-center justify-between gap-3 py-4">
            <div className="min-w-0">
              <p className="font-semibold">{user.name || user.email} <span className="ml-1 rounded-full bg-skywash px-2.5 py-0.5 text-xs font-semibold text-ember-deep">You</span></p>
              <p className="truncate text-sm text-muted">{user.email}</p>
            </div>
            <span className="rounded-full bg-ink px-3 py-1 text-sm font-semibold text-onink">Owner</span>
          </li>
          {team.map((m) => (
            <li key={m.id} className="flex flex-wrap items-center justify-between gap-3 py-4">
              <div className="min-w-0">
                <p className="font-semibold">{m.name}</p>
                <p className="truncate text-sm text-muted">{m.email}</p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <label htmlFor={`role-${m.id}`} className="sr-only">Role for {m.name}</label>
                <select
                  id={`role-${m.id}`}
                  value={m.role}
                  onChange={(e) => changeRole(m, e.target.value)}
                  className="min-h-11 rounded-md border border-ink/40 bg-white px-3 text-sm font-medium text-ink"
                >
                  {ROLES.map(([r]) => <option key={r} value={r}>{r}</option>)}
                </select>
                {confirmId === m.id ? (
                  <>
                    <button type="button" onClick={() => remove(m)} className="min-h-11 rounded-md bg-rose-ink px-4 text-sm font-semibold text-white">Remove {m.name}</button>
                    <button type="button" onClick={() => setConfirmId(null)} className="min-h-11 rounded-md border border-ink/40 px-4 text-sm font-semibold">Keep</button>
                  </>
                ) : (
                  <button type="button" onClick={() => setConfirmId(m.id)} className="inline-flex min-h-11 items-center gap-2 rounded-md border border-ink/40 px-3 text-sm font-semibold hover:bg-card">
                    <Trash width={16} height={16} /> Remove<span className="sr-only"> {m.name}</span>
                  </button>
                )}
              </div>
            </li>
          ))}
        </ul>
        {team.length === 0 && <p className="mt-4 rounded-md bg-card px-4 py-3 text-muted">No one else yet. Add your first team member to get started.</p>}
      </section>
    </div>
  );
}



function Billing() {
  const [data, setData] = useState(null);
  const [interval, setBillingInterval] = useState("monthly");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const params = new URLSearchParams(window.location.search);
  const outcome = params.get("billing");

  useEffect(() => {
    let live = true;
    api.billing.subscription()
      .then((d) => { if (live) setData(d); })
      .catch(() => { if (live) setError("We couldn\u2019t load your billing details. Please refresh."); });
    return () => { live = false; };
  }, []);

  async function go(action, key) {
    setBusy(key); setError("");
    try {
      const r = await action();
      if (r?.url) { window.location.href = r.url; return; }
      setError("The payment provider didn\u2019t return a link. Please try again.");
    } catch (e) {
      setError(e?.body?.detail || "Something went wrong. Please try again.");
    } finally { setBusy(""); }
  }

  const sub = data?.subscription;
  const money = (pence) => "\u00a3" + (pence / 100).toLocaleString("en-GB", { minimumFractionDigits: pence % 100 ? 2 : 0 });
  return (
    <section aria-labelledby="billing-h" className="rounded-xl border border-line bg-white p-6">
      <h2 id="billing-h" className="text-2xl font-bold">Billing</h2>
      {outcome === "success" && <p role="status" className="mt-3 rounded-md bg-skywash px-4 py-3 font-medium text-ink">Payment received. Your plan updates here once Stripe confirms it, usually within a minute.</p>}
      {outcome === "cancelled" && <p role="status" className="mt-3 rounded-md bg-card px-4 py-3 font-medium text-ink">Checkout cancelled. Nothing was charged.</p>}
      {error && <p role="alert" className="mt-3 rounded-md bg-rose-soft px-4 py-3 font-medium text-rose-ink">{error}</p>}
      {!data && !error && <p className="mt-3 text-muted" role="status">Loading billing…</p>}
      {data && (
        <>
          <p className="mt-3 leading-relaxed text-muted">
            Current plan: <strong className="text-ink">{sub.plan_name}</strong>
            {sub.status && sub.status !== "free" ? <> · {sub.status}{sub.cancel_at_period_end ? " \u00b7 cancels at period end" : ""}</> : null}
            {sub.current_period_end ? <> \u00b7 renews {new Date(sub.current_period_end * 1000).toLocaleDateString("en-GB")}</> : null}
          </p>
          {!data.billing_configured && <p className="mt-3 rounded-md bg-card px-4 py-3 text-muted">Online billing is not switched on yet. Your current plan is unaffected.</p>}
          <div className="mt-4 flex gap-2" role="group" aria-label="Billing interval">
            {["monthly", "annual"].map((i) => (
              <button key={i} type="button" onClick={() => setBillingInterval(i)} aria-pressed={interval === i}
                className={`min-h-11 rounded-md px-4 text-sm font-semibold ${interval === i ? "bg-sky text-ink" : "border border-ink/40"}`}>
                {i === "monthly" ? "Monthly" : "Annual"}
              </button>
            ))}
          </div>
          <ul className="mt-4 space-y-3">
            {data.plans.map((plan) => {
              const price = plan[interval] || plan.monthly;
              const current = sub.plan_key === plan.key && (sub.interval === interval || plan.key === "practice-free");
              return (
                <li key={plan.key} className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-line p-4">
                  <span>
                    <span className="block font-semibold">{plan.name}</span>
                    <span className="block text-sm text-muted">{price ? `${money(price.amount_pence)} / ${interval === "annual" && plan.annual ? "year" : "month"}` : "Monthly only"}</span>
                  </span>
                  {current ? (
                    <span className="rounded-md bg-skywash px-3 py-2 text-sm font-semibold text-ink">Current plan</span>
                  ) : price && (
                    <button type="button" disabled={!data.billing_configured || busy === plan.key}
                      onClick={() => go(() => api.billing.checkout(price.price_id), plan.key)}
                      className="min-h-11 rounded-md bg-sky px-4 text-sm font-semibold text-ink hover:bg-sky-hover disabled:opacity-70">
                      {busy === plan.key ? "Opening checkout\u2026" : `Choose ${plan.name}`}
                    </button>
                  )}
                </li>
              );
            })}
          </ul>
          {data.has_customer && (
            <button type="button" disabled={busy === "portal"} onClick={() => go(() => api.billing.portal(), "portal")}
              className="mt-4 min-h-11 rounded-md border border-ink/40 px-4 text-sm font-semibold hover:bg-card disabled:opacity-70">
              {busy === "portal" ? "Opening\u2026" : "Manage billing"}
            </button>
          )}
          <p className="mt-3 text-sm text-muted">Payments are processed by Stripe. BidSmith never sees or stores card numbers.</p>
        </>
      )}
    </section>
  );
}

function Settings({ user, onUser }) {
  const [p, setP] = useState({ name: user.name || "", organisation: user.organisation || "", job_title: user.job_title || "" });
  const [n, setN] = useState({
    notify_deadlines: !!user.notify_deadlines,
    notify_team: !!user.notify_team,
    notify_product: !!user.notify_product,
  });
  const [errors, setErrors] = useState({});
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState({ profile: "", prefs: "" });
  const set = (k) => (e) => setP((s) => ({ ...s, [k]: e.target.value }));
  const tick = (k) => (e) => setN((s) => ({ ...s, [k]: e.target.checked }));

  async function saveProfile(e) {
    e.preventDefault();
    const errs = {};
    if (!p.name.trim()) errs.name = "Please enter your name.";
    setErrors(errs);
    setNotice((s) => ({ ...s, profile: "" }));
    if (Object.keys(errs).length) return;
    setBusy("profile");
    try {
      await api.profile.update({ name: p.name.trim().slice(0, 100), organisation: p.organisation.trim().slice(0, 100), job_title: p.job_title.trim().slice(0, 100) });
      onUser();
      setNotice((s) => ({ ...s, profile: "Your details have been saved." }));
    } catch {
      setErrors({ profileForm: "We couldn’t save your details. Please try again." });
    } finally {
      setBusy("");
    }
  }

  async function savePrefs(e) {
    e.preventDefault();
    setErrors({});
    setNotice((s) => ({ ...s, prefs: "" }));
    setBusy("prefs");
    try {
      await api.profile.update(n);
      onUser();
      setNotice((s) => ({ ...s, prefs: "Your notification choices have been saved." }));
    } catch {
      setErrors({ prefsForm: "We couldn’t save your choices. Please try again." });
    } finally {
      setBusy("");
    }
  }

  const prefs = [
    ["notify_deadlines", "Bid deadlines", "A reminder as a bid deadline gets close."],
    ["notify_team", "Team activity", "When someone is added to your team or changes a bid."],
    ["notify_product", "BidSmith news", "Updates about new features and the pilot."],
  ];

  return (
    <div className="grid gap-8 lg:grid-cols-2 lg:items-start">
      <section aria-labelledby="profile-h" className="rounded-xl border border-line bg-white p-6">
        <h2 id="profile-h" className="flex items-center gap-3 text-2xl font-bold"><UserCog width={26} height={26} className="text-ember-deep" /> Account and profile</h2>
        <form onSubmit={saveProfile} noValidate className="mt-5 space-y-5">
          <Field id="st-name" label="Full name" error={errors.name}>
            <input id="st-name" autoComplete="name" value={p.name} onChange={set("name")} className={fieldCls} aria-invalid={errors.name ? "true" : undefined} aria-describedby={errors.name ? "st-name-error" : undefined} />
          </Field>
          <Field id="st-email" label="Email address">
            <input id="st-email" type="email" value={user.email || ""} readOnly aria-describedby="st-email-note" className={fieldCls + " bg-card text-muted"} />
            <p id="st-email-note" className="mt-1.5 text-sm text-muted">Your sign-in email can’t be changed here.</p>
          </Field>
          <Field id="st-org" label="Organisation">
            <input id="st-org" autoComplete="organization" value={p.organisation} onChange={set("organisation")} className={fieldCls} />
          </Field>
          <Field id="st-job" label="Job title">
            <input id="st-job" autoComplete="organization-title" value={p.job_title} onChange={set("job_title")} className={fieldCls} />
          </Field>
          {errors.profileForm && <p role="alert" className="rounded-md bg-rose-soft px-4 py-3 font-medium text-rose-ink">{errors.profileForm}</p>}
          {notice.profile && <p role="status" className="rounded-md bg-skywash px-4 py-3 font-medium text-ink">{notice.profile}</p>}
          <button type="submit" disabled={busy === "profile"} className={primaryBtn}>{busy === "profile" ? "Saving…" : "Save details"}</button>
        </form>
      </section>

      <div className="space-y-8">
        <Billing />
        <section aria-labelledby="notif-h" className="rounded-xl border border-line bg-white p-6">
          <h2 id="notif-h" className="flex items-center gap-3 text-2xl font-bold"><Bell width={26} height={26} className="text-ember-deep" /> Notification preferences</h2>
          <p className="mt-3 leading-relaxed text-muted">Choose what you would like to hear about. Your choices are saved to your account. BidSmith does not send notification emails yet, so nothing will arrive until that is switched on.</p>
          <form onSubmit={savePrefs} className="mt-5 space-y-4">
            <fieldset>
              <legend className="sr-only">Notify me about</legend>
              <div className="space-y-3">
                {prefs.map(([k, label, hint]) => (
                  <label key={k} htmlFor={`st-${k}`} className="flex min-h-12 cursor-pointer items-start gap-3 rounded-md border border-line p-3">
                    <input id={`st-${k}`} type="checkbox" checked={n[k]} onChange={tick(k)} className="mt-1 h-5 w-5 shrink-0 accent-ink" />
                    <span><span className="block font-semibold">{label}</span><span className="block text-sm text-muted">{hint}</span></span>
                  </label>
                ))}
              </div>
            </fieldset>
            {errors.prefsForm && <p role="alert" className="rounded-md bg-rose-soft px-4 py-3 font-medium text-rose-ink">{errors.prefsForm}</p>}
            {notice.prefs && <p role="status" className="rounded-md bg-skywash px-4 py-3 font-medium text-ink">{notice.prefs}</p>}
            <button type="submit" disabled={busy === "prefs"} className={primaryBtn}>{busy === "prefs" ? "Saving…" : "Save preferences"}</button>
          </form>
        </section>

        <section aria-labelledby="audit-h" className="rounded-xl border border-line bg-card p-6">
          <h2 id="audit-h" className="text-xl font-bold">Audit history</h2>
          <p className="mt-2 leading-relaxed text-muted">A readable record of who did what, and when, is in Compliance tools, together with download-all-data. <Link to="/trust" className="text-link font-semibold text-ember-deep">See what is ready and what is planned</Link>.</p>
        </section>
      </div>
    </div>
  );
}

const NAV = [
  ["overview", "Dashboard", LayoutDashboard],
  ["bids", "Bids", Briefcase],
  ["tenders", "Find a tender", CalendarClock],
  ["evidence", "Evidence review", ShieldCheck],
  ["bidtools", "Bid tools", Briefcase],
  ["trust", "Compliance tools", CheckCircle],
  ["team", "Team", Users],
  ["settings", "Settings", Settings2],
];

function Dashboard({ user, onSignOut, onUser }) {
  const [tab, setTab] = useState("overview");
  const [team, setTeam] = useState([]);
  const [bids, setBids] = useState([]);
  const [loadError, setLoadError] = useState(false);
  const [loading, setLoading] = useState(true);

  const reload = useCallback(async () => {
    try {
      const [t, b] = await Promise.all([
        api.team.list(),
        api.bids.list(),
      ]);
      setTeam(t);
      setBids(b);
      setLoadError(false);
    } catch {
      setLoadError(true);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { reload(); }, [reload]);

  const first = (user.name || "there").split(" ")[0];
  const titles = { overview: `Welcome, ${first}.`, bids: "Your bids", tenders: "Find a tender", evidence: "Evidence review", bidtools: "Bid tools", trust: "Compliance tools", team: "Your team", settings: "Settings" };

  const item = ([id, label, Icon]) => (
    <button
      key={id}
      type="button"
      aria-current={tab === id ? "page" : undefined}
      onClick={() => setTab(id)}
      className={`nav-item inline-flex min-h-12 shrink-0 items-center gap-3 rounded-md px-4 text-base font-semibold ${tab === id ? "bg-sky text-ink" : "text-onink hover:bg-white/10"}`}
    >
      <Icon width={20} height={20} /> {label}
    </button>
  );

  return (
    <>
    <div className="min-h-screen bg-card text-ink lg:grid lg:grid-cols-[17rem_1fr]">
      <aside className="on-dark bg-ink text-onink lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col">
        <div className="flex items-center justify-between gap-3 px-4 py-4 lg:block lg:px-6 lg:py-6">
          <Logo dark />
          <button type="button" onClick={onSignOut} className="inline-flex min-h-11 items-center gap-2 rounded-md border border-onink/40 px-3 text-sm font-semibold text-onink hover:bg-white hover:text-ink lg:hidden">
            <LogOut width={16} height={16} /> Sign out
          </button>
        </div>
        <nav aria-label="Workspace" className="flex gap-2 overflow-x-auto px-3 pb-3 lg:flex-1 lg:flex-col lg:px-4 lg:pb-0">
          {NAV.map(item)}
        </nav>
        <div className="hidden px-4 pb-6 lg:block">
          <div className="border-t border-onink/20 pt-4">
            <p className="truncate font-semibold">{user.name || user.email}</p>
            <p className="truncate text-sm text-onink-muted">{user.organisation || user.email}</p>
            {user.role && <p className="mt-1 text-xs font-semibold uppercase tracking-wide text-ember-soft">Workspace role: {user.role}</p>}
            <button type="button" onClick={onSignOut} className="btn-fx mt-3 inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-md border border-onink/40 text-sm font-semibold text-onink hover:bg-white hover:text-ink">
              <LogOut width={16} height={16} /> Sign out
            </button>
            <Link to="/" className="text-link mt-3 inline-flex min-h-11 items-center gap-2 text-sm font-semibold text-ember-soft"><ArrowLeft width={16} height={16} /> Back to BidSmith.co.uk</Link>
          </div>
        </div>
      </aside>

      <main id="main" tabIndex={-1} className="min-w-0 outline-hidden">
        <header className="border-b border-line bg-white px-4 py-6 sm:px-8 sm:py-8">
          <p className="text-sm font-semibold uppercase tracking-[0.14em] text-ember-deep">{user.organisation || "Your workspace"}</p>
          <h1 key={tab} className="mt-2 text-4xl font-bold sm:text-5xl"><Words text={titles[tab]} /></h1>
        </header>
        <div className="px-4 py-6 sm:px-8 sm:py-8">
          {loading && <p role="status" className="mb-6 rounded-md bg-skywash px-4 py-3 font-medium text-ink">Loading your workspace…</p>}
          {loadError && <p role="alert" className="mb-6 rounded-md bg-rose-soft px-4 py-3 font-medium text-rose-ink">We couldn’t load your workspace just now. <button type="button" onClick={reload} className="text-link font-semibold">Try again</button></p>}
          {tab === "overview" && <Overview user={user} team={team} bids={bids} go={setTab} />}
          {tab === "bids" && <Bids user={user} team={team} bids={bids} reload={reload} />}
          {tab === "tenders" && <TenderSearch bids={bids} reload={reload} go={setTab} />}
          {tab === "evidence" && <EvidenceReview />}
          {tab === "bidtools" && <BidTools />}
          {tab === "trust" && <TrustFeatures />}
          {tab === "team" && <Team user={user} team={team} reload={reload} />}
          {tab === "settings" && <Settings user={user} onUser={onUser} />}
        </div>
      </main>
    </div>
    <SiteFooter />
    </>
  );
}

export default function Workspace() {
  const [user, setUser] = useState(() => api.auth.current());

  useEffect(() => {
    document.documentElement.classList.add("inner-page");
    const prev = document.title;
    document.title = "Workspace — BidSmith.co.uk";
    const root = document.documentElement;
    const prevTranslate = root.getAttribute("translate");
    root.setAttribute("translate", "no");
    const meta = document.createElement("meta");
    meta.name = "google";
    meta.content = "notranslate";
    document.head.appendChild(meta);
    return () => {
      root.classList.remove("inner-page");
      document.title = prev;
      if (prevTranslate === null) root.removeAttribute("translate"); else root.setAttribute("translate", prevTranslate);
      meta.remove();
    };
  }, []);

  useEffect(() => {
    window.scrollTo(0, 0);
    let alive = true;
    api.auth.restore().then((u) => { if (alive) setUser(u); });
    return () => { alive = false; };
  }, []);

  const sync = () => setUser(api.auth.current());
  const signOut = async () => { try { await api.auth.signOut(); setUser(null); } catch { window.alert("Sign-out failed. Please try again."); } };

  if (user) return <Dashboard user={user} onSignOut={signOut} onUser={sync} />;

  return (
    <>
    <div className="min-h-screen bg-white text-ink lg:grid lg:grid-cols-2">
      <section className="on-dark relative flex min-h-[22rem] flex-col justify-between overflow-hidden bg-ink p-6 text-onink sm:p-10 lg:min-h-screen">
        <img src="/static/stock_london-eye-shard-93e35e-1.jpg" alt="The River Thames running through London towards the Houses of Parliament" className="kenburns absolute inset-0 h-full w-full object-cover" />
        <div className="absolute inset-0 bg-gradient-to-t from-ink/85 via-ink/35 to-ink/10" />
        <div className="relative"><Logo dark /></div>
        <div className="relative mt-16 max-w-xl">
          <h1 className="text-4xl font-bold sm:text-6xl"><Words text="Your bid team, in one place." /></h1>
          <p className="mt-5 text-lg leading-relaxed text-white sm:text-xl">Track every bid, see the next deadlines at a glance, and give each person on your team the right role.</p>
        </div>
      </section>
      <section className="flex flex-col justify-center px-5 py-10 sm:px-10 lg:px-16">
        <div className="mx-auto w-full max-w-md">
          <Link to="/" className="text-link mb-8 inline-flex min-h-11 items-center gap-2 font-semibold text-ember-deep"><ArrowLeft width={18} height={18} /> Back to BidSmith.co.uk</Link>
          {new URLSearchParams(window.location.search).get("auth_error") && (
            <p role="alert" className="mb-5 rounded-md bg-rose-soft px-4 py-3 font-medium text-rose-ink">Sign-in didn’t complete. Please try again.</p>
          )}
          <AuthPanel onDone={sync} />
        </div>
      </section>
    </div>
    <SiteFooter />
    </>
  );
}
