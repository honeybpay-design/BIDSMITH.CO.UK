import { Link } from "react-router";

export function Container({ className = "", children }) {
  return <div className={`mx-auto w-full max-w-[112rem] px-4 sm:px-6 lg:px-10 ${className}`}>{children}</div>;
}

export function Eyebrow({ num, children, dark = false }) {
  return (
    <p className={`flex items-center gap-3 font-sans text-xs font-bold uppercase tracking-[0.16em] ${dark ? "text-ember-soft" : "text-ember-deep"}`}>
      <span aria-hidden="true" className={`h-1 w-8 shrink-0 rounded-full ${dark ? "bg-sky" : "bg-ember"}`} />
      <span>
        {num && <span className="mr-3">{num}</span>}
        {children}
      </span>
    </p>
  );
}

const base =
  "btn-fx inline-flex min-h-11 items-center justify-center gap-2 rounded-md px-6 py-2.5 text-[0.95rem] font-bold transition-colors";
const variants = {
  primary: "bg-sky text-ink hover:bg-sky-hover",
  dark: "bg-ink text-onink hover:bg-ink-2",
  ghost: "border border-ink/30 text-ink hover:bg-ink hover:text-onink",
  ghostDark: "border border-onink/40 text-onink hover:bg-onink hover:text-ink",
  light: "bg-onink text-ink hover:bg-white",
};

export function ButtonLink({ to, variant = "primary", className = "", children, ...rest }) {
  return (
    <Link to={to} className={`${base} ${variants[variant]} ${className}`} {...rest}>
      {children}
    </Link>
  );
}

export function PageHero({ eyebrow, title, children, image, alt = "", position = "center" }) {
  return (
    <section className="on-dark relative flex min-h-[26rem] items-end overflow-hidden bg-ink text-onink sm:min-h-[34rem] lg:min-h-[40rem]">
      {image && <img src={image} alt={alt} style={{ objectPosition: position }} className="kenburns bright-photo absolute inset-0 h-full w-full object-cover" />}
      <div className={image ? "absolute inset-0 bg-gradient-to-t from-ink/85 via-ink/45 to-ink/10 lg:bg-gradient-to-r lg:from-ink/80 lg:via-ink/30 lg:to-ink/0" : "absolute inset-0 bg-ink"} />
      <Container className="relative py-14 sm:py-20 lg:py-24">
        <div className="max-w-3xl">
          <div className="rise"><Eyebrow dark>{eyebrow}</Eyebrow></div>
          <h1 className="mt-5 text-[2.6rem] font-bold sm:text-6xl lg:text-[4.9rem]">{typeof title === "string" ? <Words text={title} start={0.1} /> : title}</h1>
          <div className="rise rise-2 mt-6 text-lg leading-relaxed text-white sm:text-xl">{children}</div>
        </div>
      </Container>
    </section>
  );
}

export function ImageBand({ image, alt, eyebrow, title, children, position = "center", align = "left" }) {
  return (
    <section className="on-dark relative flex min-h-[28rem] items-center overflow-hidden bg-ink text-onink sm:min-h-[36rem] lg:min-h-[44rem]">
      <img src={image} alt={alt} loading="lazy" style={{ objectPosition: position }} className="kenburns bright-photo absolute inset-0 h-full w-full object-cover" />
      <div className={`absolute inset-0 bg-ink/45 lg:bg-transparent ${align === "right" ? "lg:bg-gradient-to-l" : "lg:bg-gradient-to-r"} lg:from-ink/80 lg:via-ink/25 lg:to-ink/0`} />
      <Container className={`relative py-16 sm:py-24 ${align === "right" ? "lg:flex lg:justify-end" : ""}`}>
        <div className="max-w-2xl">
          {eyebrow && <Eyebrow dark>{eyebrow}</Eyebrow>}
          <h2 className="mt-4 text-4xl font-bold sm:text-6xl">{title}</h2>
          {children && <div className="mt-5 text-lg leading-relaxed text-white sm:text-xl">{children}</div>}
        </div>
      </Container>
    </section>
  );
}

export function Faq({ items }) {
  return (
    <div className="divide-y divide-line border-y border-ink">
      {items.map(([q, a]) => (
        <details key={q} className="group py-1">
          <summary className="flex min-h-14 cursor-pointer list-none items-center justify-between gap-6 py-3 text-lg font-semibold sm:text-xl [&::-webkit-details-marker]:hidden">
            {q}
            <span aria-hidden="true" className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-sky text-xl font-bold leading-none text-ink transition-transform group-open:rotate-45">+</span>
          </summary>
          <p className="max-w-3xl pb-5 leading-relaxed text-muted">{a}</p>
        </details>
      ))}
    </div>
  );
}

export function StatusPill({ status }) {
  const map = {
    Verified: ["bg-moss-soft text-moss", "✓"],
    "Needs review": ["bg-amber-soft text-amber-ink", "!"],
    "Insufficient evidence": ["bg-rose-soft text-rose-ink", "✕"],
  };
  const [cls, glyph] = map[status] || map["Needs review"];
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold ${cls}`}>
      <span aria-hidden="true" className="font-mono">{glyph}</span>
      {status}
    </span>
  );
}

export function Logo({ dark = false, className = "h-10 sm:h-12" }) {
  const src = dark ? "/static/bidsmith-logo-dark.png" : "/static/bidsmith-logo-light.png";
  return (
    <svg
      role="img"
      viewBox="0 0 840 229"
      style={{ aspectRatio: "840 / 229" }}
      className={`block w-auto max-w-full ${className}`}
    >
      <title>BidSmith.co.uk</title>
      <svg x="0" y="0" width="214" height="229" viewBox="0 0 214 229">
        <image href={src} x="0" y="0" width="900" height={dark ? "227" : "229"} />
      </svg>
      <text
        x="232"
        y="182"
        fontSize="104"
        fontWeight="700"
        textLength="600"
        lengthAdjust="spacingAndGlyphs"
        style={{ fontFamily: "var(--font-display)" }}
      >
        <tspan fill={dark ? "#ffffff" : "#0b1f3a"}>BidSmith</tspan>
        <tspan fill={dark ? "#38bdf8" : "#0284a8"}>.co.uk</tspan>
      </text>
    </svg>
  );
}

export function Words({ text, start = 0, step = 0.07 }) {
  return text.split(" ").filter(Boolean).map((w, i, a) => (
    <span key={i} className="word" style={{ animationDelay: `${start + i * step}s` }}>
      {w}
      {i < a.length - 1 ? "\u00A0" : ""}
    </span>
  ));
}

const slides = [
  ["/static/stock_build-crane-9afa59-0.jpg", "62% center"],
  ["/static/stock_build-crane-9afa59-1.jpg", "center"],
  ["/static/stock_london-tower-bridge-19e140-0.jpg", "62% center"],
  ["/static/stock_build-crane-9afa59-3.jpg", "60% center"],
];

export function BuildBackdrop() {
  const floors = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12];
  const blocks = [
    [40, 250, 80, 150, 0],
    [130, 160, 90, 240, 1.1],
    [230, 210, 70, 190, 2.2],
    [310, 90, 100, 310, 3.3],
    [420, 190, 80, 210, 4.4],
  ];
  return (
    <>
      {slides.map(([src, pos], i) => (
        <img
          key={src}
          src={src}
          alt=""
          aria-hidden="true"
          style={{ objectPosition: pos }}
          className={`slide slide-${i} absolute inset-0 h-full w-full object-cover`}
        />
      ))}
      <svg
        aria-hidden="true"
        viewBox="0 0 540 420"
        className="build-layer pointer-events-none absolute bottom-0 right-0 hidden h-[78%] w-[46%] opacity-70 lg:block"
        preserveAspectRatio="xMaxYMax meet"
      >
        <defs>
          <pattern id="floors" width="10" height="16" patternUnits="userSpaceOnUse">
            <path d="M0 15.5H10" stroke="#38BDF8" strokeOpacity=".55" strokeWidth="1" />
            <path d="M3 4h4v6H3z" fill="#38BDF8" fillOpacity=".25" />
          </pattern>
        </defs>
        <path d="M10 410H530" stroke="#38BDF8" strokeWidth="2" />
        {blocks.map(([x, y, w, h, d]) => (
          <g key={x}>
            <rect className="build" style={{ animationDelay: `${d * 0.35}s` }} x={x} y={y} width={w} height={h} fill="url(#floors)" stroke="#38BDF8" strokeWidth="2" />
          </g>
        ))}
        {floors.slice(0, 1).map((f) => (
          <g key={f} stroke="#FFFFFF" strokeOpacity=".85" strokeWidth="2" fill="none">
            <path d="M500 410V60M480 410V60M480 60h20M480 120h20M480 180h20M480 240h20M480 300h20M480 360h20" />
            <g className="crane-arm">
              <path d="M420 60H530M430 60V30M520 60V30M430 30H520M490 60V30" />
              <path d="M440 60V110M436 110h8" />
            </g>
          </g>
        ))}
      </svg>
    </>
  );
}
