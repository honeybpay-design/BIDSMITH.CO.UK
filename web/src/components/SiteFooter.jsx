import { Link } from "react-router";
import { Container, Logo } from "./ui.jsx";

export const nav = [
  { to: "/platform", label: "Platform" },
  { to: "/compliance-tracker", label: "Compliance tracker" },
  { to: "/trust", label: "Trust & security" },
  { to: "/pricing", label: "Plans" },
  { to: "/preview", label: "Product preview" },
  { to: "/workspace", label: "Workspace" },
];

const legal = [
  { to: "/privacy", label: "Privacy" },
  { to: "/terms", label: "Terms" },
  { to: "/accessibility", label: "Accessibility" },
  { to: "/cookies", label: "Cookies" },
  { to: "/early-access#contact", label: "Contact" },
];

export default function SiteFooter() {
  return (
    <footer className="on-dark bg-ink text-onink">
      <Container className="py-14">
        <div className="grid gap-10 md:grid-cols-[1.4fr_1fr_1fr]">
          <div>
            <Logo dark />
            <p className="mt-4 max-w-sm leading-relaxed text-onink-muted">
              Intelligent bid management for the UK public procurement market. AI assists; people decide.
            </p>
          </div>
          <div>
            <h2 className="font-sans text-xs font-bold uppercase tracking-[0.16em] text-ember-soft">Explore</h2>
            <ul className="mt-4 space-y-1">
              {nav.map((n) => (
                <li key={n.to}>
                  <Link to={n.to} className="inline-flex min-h-9 items-center text-onink">{n.label}</Link>
                </li>
              ))}
            </ul>
          </div>
          <div>
            <h2 className="font-sans text-xs font-bold uppercase tracking-[0.16em] text-ember-soft">Get involved</h2>
            <ul className="mt-4 space-y-1">
              <li><Link to="/early-access" className="inline-flex min-h-9 items-center text-onink">Join early access</Link></li>
              <li><Link to="/workspace" className="inline-flex min-h-9 items-center text-onink">Workspace sign in</Link></li>
              <li><Link to="/pricing" className="inline-flex min-h-9 items-center text-onink">Plans & pricing</Link></li>
              <li><Link to="/early-access#contact" className="inline-flex min-h-9 items-center text-onink">Contact</Link></li>
            </ul>
            <p className="mt-4 text-sm font-semibold text-onink">Email us</p>
            <ul className="mt-1">
              <li>
                <a href="mailto:info@bidsmith.co.uk" className="inline-flex min-h-9 items-center break-all font-medium text-onink underline underline-offset-4">info@bidsmith.co.uk</a>
              </li>
              <li>
                <a href="mailto:hello@bidsmith.co.uk" className="inline-flex min-h-9 items-center break-all font-medium text-onink underline underline-offset-4">hello@bidsmith.co.uk</a>
              </li>
              <li>
                <a href="mailto:Netzero@bidsmith.co.uk" className="inline-flex min-h-9 items-center break-all font-medium text-onink underline underline-offset-4">Netzero@bidsmith.co.uk</a>
              </li>
            </ul>
            <p className="mt-4 flex flex-wrap items-center gap-x-1 text-sm font-semibold text-onink">
              <span>Agent Smith —</span>
              <a href="tel:+442046464481" className="inline-flex min-h-9 items-center font-medium text-onink underline underline-offset-4">+44 20 4646 4481</a>
            </p>
            <p className="text-sm text-onink-muted">Monday–Friday, 10:00–18:00</p>
          </div>
        </div>
        <div className="mt-12 border-t border-onink/20 pt-6 text-sm leading-relaxed text-onink-muted">
          <nav aria-label="Legal" className="mb-5">
            <ul className="flex flex-wrap gap-x-6 gap-y-1">
              {legal.map((l) => (
                <li key={l.to}><Link to={l.to} className="inline-flex min-h-11 items-center font-medium text-onink">{l.label}</Link></li>
              ))}
            </ul>
          </nav>
          <p>
            BidSmith is a product of Honey-B2024 Ltd. BidSmith supports decision-making and does not provide legal
            advice, guarantee contract awards or submit bids on your behalf. Regulatory monitoring is not legal assurance.
          </p>
          <p className="mt-2">
            Honey-B2024 Ltd. Companies House 15744305. Registered office: 3rd Floor, 86-90 Paul Street, London, England, EC2A 4NE. ICO registration ZC178845.
          </p>
          <p className="mt-2">&copy; 2026 Honey-B2024 Ltd. All rights reserved.</p>
        </div>
      </Container>
    </footer>
  );
}
