// SAMPLE DATA ONLY. Fictional tenders, buyers and evidence used to illustrate the product.
// The real list comes from GET /v1/opportunities once VITE_API_URL is set.
export const sampleOpportunities = [
  {
    id: "NB-0412",
    title: "Grounds maintenance framework, 4 years",
    buyer: "Northfield Borough Council",
    category: "Services",
    cpv: "77314000",
    regime: "Procurement Act 2023",
    deadline: "21 Jan 2027, 12:00",
    value: "£1.2m",
    checks: [["Eligibility", "Verified", "Turnover and insurance thresholds met"], ["Deadline", "Verified", "7 weeks remaining in sample timeline"], ["Delivery risk", "Needs review", "Mobilisation within 30 days of award"]],
    reqs: [
      ["Q1.1 Company structure", true, "Companies House extract · p.1", "Verified"],
      ["Q2.3 Health and safety management", true, "H&S policy v3.1 · p.4", "Verified"],
      ["Q3.2 Public liability insurance, £5m", true, "Insurance certificate · expires 14 Mar 2027", "Needs review"],
      ["Q4.1 Social value commitments", false, "No matching evidence found", "Insufficient evidence"],
    ],
  },
  {
    id: "WM-0087",
    title: "Supply of clinical consumables",
    buyer: "Westmarsh Integrated Care Board",
    category: "Goods",
    cpv: "33140000",
    regime: "Procurement Act 2023",
    deadline: "04 Feb 2027, 17:00",
    value: "£640k",
    checks: [["Eligibility", "Needs review", "Product registration evidence to confirm"], ["Deadline", "Verified", "10 weeks remaining in sample timeline"], ["Delivery risk", "Verified", "Existing logistics capacity"]],
    reqs: [
      ["Q1.4 Product registration", true, "Registration certificate · p.2", "Needs review"],
      ["Q2.1 Supply chain resilience", true, "Continuity plan v2 · p.6", "Verified"],
      ["Q3.5 Modern slavery statement", true, "Statement 2026 · p.1", "Verified"],
    ],
  },
  {
    id: "HH-0231",
    title: "Roof replacement programme, phase 2",
    buyer: "Harbourside Housing Partnership",
    category: "Works",
    cpv: "45261000",
    regime: "Legacy rules (begun before 24 Feb 2025)",
    deadline: "12 Jan 2027, 14:00",
    value: "£3.4m",
    checks: [["Eligibility", "Needs review", "Regime differs, legacy rules apply"], ["Deadline", "Needs review", "Tight turnaround for site visits"], ["Delivery risk", "Insufficient evidence", "No comparable project above £3m on file"]],
    reqs: [
      ["Q1.2 Comparable projects", true, "No matching evidence found", "Insufficient evidence"],
      ["Q2.2 Construction phase plan", true, "Template plan v4 · p.3", "Verified"],
      ["Q2.6 Apprenticeships", false, "Training record 2026 · p.1", "Needs review"],
    ],
  },
];
