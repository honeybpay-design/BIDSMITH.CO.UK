import { lazy, Suspense, useEffect } from "react";
import { Routes, Route, useLocation } from "react-router";
import Layout from "./components/Layout.jsx";

const Home = lazy(() => import("./pages/Home.jsx"));
const Platform = lazy(() => import("./pages/Platform.jsx"));
const Tracker = lazy(() => import("./pages/Tracker.jsx"));
const Trust = lazy(() => import("./pages/Trust.jsx"));
const Pricing = lazy(() => import("./pages/Pricing.jsx"));
const Preview = lazy(() => import("./pages/Preview.jsx"));
const EarlyAccess = lazy(() => import("./pages/EarlyAccess.jsx"));
const Workspace = lazy(() => import("./pages/Workspace.jsx"));
const NotFound = lazy(() => import("./pages/NotFound.jsx"));
const Privacy = lazy(() => import("./pages/Legal.jsx").then((m) => ({ default: m.Privacy })));
const Terms = lazy(() => import("./pages/Legal.jsx").then((m) => ({ default: m.Terms })));
const Accessibility = lazy(() => import("./pages/Legal.jsx").then((m) => ({ default: m.Accessibility })));
const Cookies = lazy(() => import("./pages/Legal.jsx").then((m) => ({ default: m.Cookies })));
const HowWeUseAI = lazy(() => import("./pages/Legal.jsx").then((m) => ({ default: m.HowWeUseAI })));

function PageLoading() {
  return (
    <main role="status" aria-live="polite" className="mx-auto flex min-h-[40vh] max-w-7xl items-center justify-center px-6 py-16 text-sm font-medium text-muted">
      Loading BidSmith…
    </main>
  );
}

function page(element) {
  return <Suspense fallback={<PageLoading />}>{element}</Suspense>;
}

export default function App() {
  const { pathname } = useLocation();
  useEffect(() => {
    const url = `https://bidsmith.co.uk${pathname === "/" ? "/" : pathname.replace(/\/$/, "")}`;
    let link = document.querySelector('link[rel="canonical"]');
    if (!link) { link = document.createElement("link"); link.rel = "canonical"; document.head.appendChild(link); }
    link.href = url;
  }, [pathname]);
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={page(<Home />)} />
        <Route path="/platform" element={page(<Platform />)} />
        <Route path="/compliance-tracker" element={page(<Tracker />)} />
        <Route path="/trust" element={page(<Trust />)} />
        <Route path="/pricing" element={page(<Pricing />)} />
        <Route path="/preview" element={page(<Preview />)} />
        <Route path="/early-access" element={page(<EarlyAccess />)} />
        <Route path="/privacy" element={page(<Privacy />)} />
        <Route path="/terms" element={page(<Terms />)} />
        <Route path="/accessibility" element={page(<Accessibility />)} />
        <Route path="/cookies" element={page(<Cookies />)} />
        <Route path="/how-we-use-ai" element={page(<HowWeUseAI />)} />
        <Route path="*" element={page(<NotFound />)} />
      </Route>
      <Route path="/workspace" element={page(<Workspace />)} />
    </Routes>
  );
}
