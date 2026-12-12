import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router";
import App from "./App.jsx";
import "./index.css";

// One router for the whole app. The platform sets its basename for whichever base path the
// site is served from (live, preview, snapshots), so none is passed here.
createRoot(document.getElementById("root")).render(
  <StrictMode>
    <BrowserRouter>
      <div role="note" style={{background:"#fef3c7",color:"#713f12",padding:"10px 16px",textAlign:"center",fontSize:"14px"}}>Engineering preview — not a live procurement service. Do not enter confidential or personal information. Sign-in and public forms are disabled on Azure until pilot configuration is complete.</div>
      <App />
    </BrowserRouter>
  </StrictMode>,
);
