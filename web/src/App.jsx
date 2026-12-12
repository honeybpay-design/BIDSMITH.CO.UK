import { Routes, Route } from "react-router";
import Layout from "./components/Layout.jsx";
import Home from "./pages/Home.jsx";
import Platform from "./pages/Platform.jsx";
import Tracker from "./pages/Tracker.jsx";
import Trust from "./pages/Trust.jsx";
import Pricing from "./pages/Pricing.jsx";
import Preview from "./pages/Preview.jsx";
import EarlyAccess from "./pages/EarlyAccess.jsx";
import Workspace from "./pages/Workspace.jsx";
import { Privacy, Terms, Accessibility, Cookies, HowWeUseAI } from "./pages/Legal.jsx";
import NotFound from "./pages/NotFound.jsx";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Home />} />
        <Route path="/platform" element={<Platform />} />
        <Route path="/compliance-tracker" element={<Tracker />} />
        <Route path="/trust" element={<Trust />} />
        <Route path="/pricing" element={<Pricing />} />
        <Route path="/preview" element={<Preview />} />
        <Route path="/early-access" element={<EarlyAccess />} />
        <Route path="/privacy" element={<Privacy />} />
        <Route path="/terms" element={<Terms />} />
        <Route path="/accessibility" element={<Accessibility />} />
        <Route path="/cookies" element={<Cookies />} />
        <Route path="/how-we-use-ai" element={<HowWeUseAI />} />
        <Route path="*" element={<NotFound />} />
      </Route>
      <Route path="/workspace" element={<Workspace />} />
    </Routes>
  );
}
