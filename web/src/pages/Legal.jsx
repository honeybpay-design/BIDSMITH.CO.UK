import { useEffect } from "react";
import { Link } from "react-router";
import { Container, Eyebrow } from "../components/ui.jsx";

const UPDATED = "2 December 2026";

function LegalPage({ title, intro, sections }) {
  useEffect(() => {
    const prev = document.title;
    document.title = `${title} — BidSmith.co.uk`;
    return () => { document.title = prev; };
  }, [title]);
  return (
    <section className="bg-grid no-reveal">
      <Container className="py-14 sm:py-20">
        <div className="max-w-3xl">
          <div className="rise"><Eyebrow>Legal</Eyebrow></div>
          <h1 className="rise rise-1 mt-4 text-5xl font-bold sm:text-6xl">{title}</h1>
          <p className="rise rise-2 mt-3 font-mono text-sm text-muted">Last updated: {UPDATED}</p>
          <p className="rise rise-2 mt-6 text-lg leading-relaxed text-muted">{intro}</p>
          <div className="mt-10 space-y-10">
            {sections.map(([h, body]) => (
              <section key={h}>
                <h2 className="text-2xl font-bold sm:text-3xl">{h}</h2>
                <div className="mt-3 space-y-3 leading-relaxed">
                  {body.map((p, i) => (Array.isArray(p) ? (
                    <ul key={i} className="list-disc space-y-1.5 pl-6">{p.map((li) => <li key={li}>{li}</li>)}</ul>
                  ) : (p && typeof p === "object" && p.link) ? (
                    <p key={i}><Link to={p.link[1]} className="text-link font-semibold text-ember-deep">{p.link[0]}</Link></p>
                  ) : <p key={i}>{p}</p>))}
                </div>
              </section>
            ))}
          </div>
          <p className="mt-12 border-t border-line pt-6 text-muted">
            Questions about this page? <Link to="/early-access#contact" className="text-link font-semibold text-ember-deep">Contact us</Link>.
          </p>
        </div>
      </Container>
    </section>
  );
}

const EMAIL = "info@bidsmith.co.uk";

export function Privacy() {
  return (
    <LegalPage
      title="Privacy notice"
      intro="This notice explains what personal information BidSmith.co.uk collects, why, and what your rights are under UK data protection law (the UK GDPR and the Data Protection Act 2018). BidSmith is a bid-management platform for UK public-sector tenders, and we aim to collect as little personal information as we can."
      sections={[
        ["Who we are", [
          "BidSmith.co.uk is operated by Honey-B2024 Ltd, which is the controller of the personal information described here.",
          "Honey-B2024 Ltd is registered with Companies House under number 15744305. Registered office: 3rd Floor, 86-90 Paul Street, London, England, EC2A 4NE. We are registered with the Information Commissioner’s Office (ICO) under registration number ZC178845.",
          `You can reach us at ${EMAIL} or through the form on the early-access page.`,
        ]],
        ["What we collect", [
          "When you join early access or contact us, we collect your name, work email address and organisation. If you choose to give them, we also collect your role, organisation size, how many tenders you respond to each year, and your message.",
          "When you create a workspace, we collect your name, email address, an organisation name (optional) and a password. Passwords are stored in protected form and are never visible to us. The bids and team members you add are stored in your workspace.",
          "We collect only what we need to do the work. We do not ask for payment details, because early access does not take payments.",
          "We use this information to contact you about early access and your questions, to provide the workspace you create, and to keep the service secure. We do not use it for automated decisions that have legal or similarly significant effects on you.",
        ]],
        ["Who sees it", [
          "We do not sell personal information, and we do not use it for advertising.",
          "It is held by the hosting provider that runs this site on our behalf, under instructions from us. It is shared with others only where the law requires it, or where you ask us to share it.",
          "Our commitment is to process your information in the UK. We will publish where it is hosted, and who our suppliers are, before the pilot starts.",
        ]],
        ["How long we keep it", [
          "We keep early-access details until the pilot has launched and you have had the chance to take part, or until you ask us to delete them. Workspace data is kept until you ask us to delete the workspace.",
          "You can ask us to delete your information at any time.",
        ]],
        ["Your rights", [
          "Under UK data protection law you can ask to see the information we hold about you, to correct it, to delete it, to restrict or object to its use, and to receive a copy in a portable format.",
          `To use any of these rights, email ${EMAIL} or use the form on the early-access page, and say what you would like us to do. We will reply within one month.`,
          "If you are unhappy with how we handle your information, you can complain to the Information Commissioner’s Office at ico.org.uk or on 0303 123 1113. We would appreciate the chance to put things right first.",
        ]],
        ["Bid content and AI", [
          "AI in BidSmith only assists. It drafts suggestions for your team, a named person must approve every version before anything is exported or sent, and AI never submits a bid for you.",
          "We never use your confidential bid content, or any other customer information, to train AI models.",
          "The tender-reading and drafting features described on this site are planned for the pilot and are not yet available. No AI runs on your information today.",
          "You can read more on our page about how we use AI:",
          { link: ["How we use AI", "/how-we-use-ai"] },
        ]],
      ]}
    />
  );
}

export function Terms() {
  return (
    <LegalPage
      title="Terms of use"
      intro="These terms apply when you use the BidSmith.co.uk website and the early-access workspace. By using them you agree to these terms. If you do not agree, please do not use the site."
      sections={[
        ["About the service", [
          "BidSmith.co.uk is a bid-management platform for UK public-sector tenders, operated by Honey-B2024 Ltd (Companies House number 15744305; registered office 3rd Floor, 86-90 Paul Street, London, England, EC2A 4NE).",
          "The workspace is an early-access preview. Features may change or be withdrawn, and the core bid workflow is planned for a pilot rather than available today. Any tenders, buyers and evidence shown in the product preview are fictional examples, not real opportunities.",
        ]],
        ["AI drafts and approval", [
          "AI assists with drafting only. A named person on your team must approve each version before it is exported or sent, and BidSmith never submits a bid on your behalf.",
          "BidSmith supports your decisions. It does not provide legal advice, and it does not guarantee that you will win any contract. You are responsible for the content you give to a buyer and for checking it first.",
        ]],
        ["Your responsibilities", [
          "Give accurate details, keep your password private, and remember that you are responsible for activity under your account.",
          "Only add information about people you are entitled to share, and only for bid-management purposes. Do not misuse the service, try to break into it or disrupt it, or use it to break the law. We may suspend an account that is used in these ways.",
        ]],
        ["Your content and your data", [
          "You keep ownership of the content you put into your workspace. You give us permission to store and process it only to provide the service to you.",
          "We do not sell your data and we never train AI models on it. How we handle personal information is explained in the privacy notice:",
          { link: ["Privacy notice", "/privacy"] },
        ]],
        ["Payments and pricing", [
          "Early access does not take payments, and no card details are collected. Plans and prices have not been announced.",
          "If paid plans are introduced, their prices and terms will be shown on the pricing page before you are asked to agree to anything.",
        ]],
        ["Our responsibility", [
          "We provide the early-access service as it is, without a promise that it will always be available or free of errors.",
          "Nothing in these terms limits liability that cannot lawfully be limited, including for death or personal injury caused by negligence, or for fraud. Subject to that, we are not liable for loss of profit, loss of a contract or indirect loss arising from use of the preview.",
        ]],
        ["Ending access", [
          "You can stop using the service at any time, and you can ask us to delete your workspace and information by emailing " + EMAIL + ".",
          "We may suspend or end access to the early-access preview, for example if these terms are broken or if the preview closes. We will tell you where we reasonably can.",
        ]],
        ["Changes to these terms", [
          "We may update these terms and will change the date at the top of this page when we do.",
          "These terms are governed by the law of England and Wales, and the courts of England and Wales have jurisdiction, although you may have the right to bring a claim in your own part of the UK.",
        ]],
      ]}
    />
  );
}

export function Accessibility() {
  return (
    <LegalPage
      title="Accessibility statement"
      intro="We want everyone who bids for public-sector work to be able to use BidSmith.co.uk, including disabled people and people who use assistive technology. This statement covers this website and the early-access workspace."
      sections={[
        ["Our standard", [
          "We aim to meet the Web Content Accessibility Guidelines (WCAG) 2.2 at level AA. We build with real headings, labelled form fields, visible keyboard focus, sufficient colour contrast and text descriptions for images, and we make the site work on phones, tablets and desktops.",
          "You can use the whole site with a keyboard, with a “Skip to content” link at the top of each page, and you can turn on “reduce motion” in your device settings to switch off animations and moving backgrounds.",
        ]],
        ["Known limits", [
          "We have not yet had the site independently audited, so we cannot say it fully meets WCAG 2.2 AA, and there may be problems we have not found.",
          "The product preview includes tables and status labels that we are continuing to test with assistive technology.",
        ]],
        ["Tell us about a problem", [
          `If you find something hard to use, or you need information in another format, email ${EMAIL} or use the form on the early-access page, and tell us what happened and which page it was on. We will aim to reply within 10 working days.`,
        ]],
        ["If you are not satisfied", [
          "If you are not happy with our reply, in England, Scotland and Wales you can contact the Equality Advisory and Support Service (EASS) at equalityadvisoryservice.com. In Northern Ireland you can contact the Equality Commission for Northern Ireland.",
        ]],
      ]}
    />
  );
}

export function Cookies() {
  return (
    <LegalPage
      title="Cookies and similar technologies"
      intro="This page explains what this website stores in your browser, in line with the UK’s Privacy and Electronic Communications Regulations (PECR) and the UK GDPR."
      sections={[
        ["What cookies are", [
          "Cookies are small files that a website saves in your browser. Similar technologies, such as browser storage, do the same kind of job. They can keep you signed in or remember a choice you made.",
        ]],
        ["Strictly necessary cookies", [
          "If you sign in to a workspace, your browser keeps a sign-in session so you stay signed in while you work. It is strictly necessary for the workspace to function, so it does not need your consent. It is removed when you choose Sign out.",
          "Our pages also load text styles and images when you visit. We do not use them to identify you.",
        ]],
        ["Cookies we do not use", [
          "We do not use advertising or tracking cookies, and we do not run analytics on this site. If we ever add analytics or other optional cookies, we will ask for your consent first and update this page.",
        ]],
        ["Managing cookies", [
          "You can clear stored site data, or set your browser to block or delete cookies, at any time in your browser settings. The public pages work without them, but you will be signed out of your workspace and will not be able to stay signed in.",
          `Questions about cookies? Email ${EMAIL}.`,
        ]],
      ]}
    />
  );
}

export function HowWeUseAI() {
  return (
    <LegalPage
      title="How we use AI"
      intro="A short, plain explanation of the part AI plays in BidSmith. The AI features described here are planned for the 2027 pilot, with dates to be confirmed. They are not available yet, and no AI runs on your information today."
      sections={[
        ["What the AI does", ["It reads a tender and the evidence you choose to give it, suggests the requirements it finds, and drafts answers for your team to edit. It is an assistant. It does not make decisions."]],
        ["What the AI never does", [[
          "It never submits a bid for you.",
          "It never approves its own work. A named person on your team must approve every version.",
          "It never learns from your data. We never train AI models on your information.",
        ]]],
        ["Evidence, or an honest “I don’t know”", ["Every answer must cite the evidence it relies on. If there is no evidence, the AI says it does not know instead of guessing."]],
        ["Records you can check", ["The model name and version used are recorded with each draft, so you can see what produced it."]],
        ["Your information", ["Your data is never sold. Our commitment is to process it in the UK, and we will publish where the AI models run, and who our suppliers are, before the pilot starts. You can ask us to delete your information at any time."]],
        ["More detail", [{ link: ["Trust & security", "/trust"] }, { link: ["Privacy notice", "/privacy"] }]],
      ]}
    />
  );
}
