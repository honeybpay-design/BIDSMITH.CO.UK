import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router";
import Menu from "icon:menu";
import X from "icon:x";
import { Container, Logo, ButtonLink } from "./ui.jsx";
import SiteFooter, { nav } from "./SiteFooter.jsx";

const linkCls = ({ isActive }) =>
  `nav-fx inline-flex min-h-11 items-center px-1 text-[0.95rem] font-semibold ${
    isActive ? "is-active text-ink" : "text-muted hover:text-ink"
  }`;

export default function Layout() {
  const [open, setOpen] = useState(false);
  const { pathname, hash } = useLocation();
  const headerRef = useRef(null);

  // The header is static (scrolls away), so nothing can slide half-hidden beneath it.
  useEffect(() => {
    const el = headerRef.current;
    if (!el) return;
    const root = document.documentElement;
    const bar = el.firstElementChild || el;
    const measure = () => root.style.setProperty("--header-h", bar.getBoundingClientRect().height + 1 + "px");
    measure();
    if (!("ResizeObserver" in window)) { window.addEventListener("resize", measure); return () => window.removeEventListener("resize", measure); }
    const ro = new ResizeObserver(measure);
    ro.observe(bar);
    return () => { ro.disconnect(); root.style.removeProperty("--header-h"); };
  }, []);

  useEffect(() => {
    setOpen(false);
    if (hash) {
      const target = document.getElementById(decodeURIComponent(hash.slice(1)));
      if (target) { target.scrollIntoView(); return; }
    }
    window.scrollTo(0, 0);
  }, [pathname, hash]);

  useEffect(() => {
    const root = document.documentElement;
    root.classList.toggle("inner-page", pathname !== "/");
    return () => root.classList.remove("inner-page");
  }, [pathname]);

  useEffect(() => {
    if (!("IntersectionObserver" in window)) return;
    const sel = "main h2, main > section:not(:first-of-type) :is(h3, p, li, .step, figure)";
    const els = [...document.querySelectorAll(sel)].filter((el) => !el.closest("details, .rise, .no-reveal"));
    const io = new IntersectionObserver(
      (entries) => entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }),
      { threshold: 0.12 },
    );
    els.forEach((el, i) => {
      el.classList.add("reveal");
      if (el.tagName !== "H2") el.style.transitionDelay = (i % 4) * 0.09 + "s";
      io.observe(el);
    });
    return () => { io.disconnect(); els.forEach((el) => { el.classList.remove("reveal", "in"); el.style.transitionDelay = ""; }); };
  }, [pathname]);

  return (
    <div className="flex min-h-screen flex-col">
      <button
        type="button"
        onClick={() => document.getElementById("main")?.focus()}
        className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-50 focus:rounded-md focus:bg-ink focus:px-4 focus:py-2 focus:text-onink"
      >
        Skip to content
      </button>

      <div className="on-dark bg-ink text-onink">
        <Container className="flex min-h-10 items-center justify-between gap-4 text-sm">
          <p className="py-2">Intelligent bid management for UK public procurement</p>
          <Link to="/workspace" className="text-link hidden min-h-10 items-center font-semibold text-ember-soft sm:inline-flex">Sign in to your workspace</Link>
        </Container>
      </div>

      <header ref={headerRef} className="relative z-40 border-b border-line bg-white shadow-sm">
        <Container className="flex h-24 sm:h-28 items-center justify-between gap-3 sm:gap-6">
          <Link to="/" className="min-w-0 shrink rounded-md" aria-label="BidSmith.co.uk home">
            <Logo className="h-16 sm:h-20 lg:h-24" />
          </Link>
          <nav aria-label="Main" className="hidden items-center gap-5 xl:flex">
            {nav.map((n) => (
              <NavLink key={n.to} to={n.to} className={linkCls}>{n.label}</NavLink>
            ))}
          </nav>
          <div className="flex shrink-0 items-center gap-2 sm:gap-3">
            <ButtonLink to="/early-access" className="px-4! text-sm! whitespace-nowrap sm:px-6! sm:text-[0.95rem]!"><span className="sm:hidden">Join</span><span className="hidden sm:inline">Join early access</span></ButtonLink>
            <button
              type="button"
              className="inline-flex min-h-11 items-center gap-2 rounded-md border border-ink/30 px-3 text-sm font-semibold xl:hidden"
              aria-expanded={open}
              aria-controls="mobile-nav"
              onClick={() => setOpen((v) => !v)}
            >
              {open ? <X width={18} height={18} /> : <Menu width={18} height={18} />}
              {open ? "Close" : "Menu"}
            </button>
          </div>
        </Container>
        {open && (
          <nav id="mobile-nav" aria-label="Mobile" className="border-t border-line bg-white xl:hidden">
            <Container className="flex flex-col py-3">
              {nav.map((n) => (
                <NavLink
                  key={n.to}
                  to={n.to}
                  className={({ isActive }) =>
                    `flex min-h-12 items-center border-b border-line text-lg font-medium ${isActive ? "text-ember-deep" : "text-ink"}`
                  }
                >
                  {n.label}
                </NavLink>
              ))}
              <ButtonLink to="/early-access" className="mt-4">Join early access</ButtonLink>
            </Container>
          </nav>
        )}
      </header>

      <main id="main" tabIndex={-1} className="flex-1 outline-hidden">
        <Outlet />
      </main>
      <SiteFooter />
    </div>
  );
}
