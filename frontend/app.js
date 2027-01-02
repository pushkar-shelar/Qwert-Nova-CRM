/* ==========================================================================
   Qwerty Nova CRM — Stitch Dark Analytics Application
   ========================================================================== */

const ICONS = {
  "layout-dashboard": '<rect width="7" height="9" x="3" y="3" rx="1"/><rect width="7" height="5" x="14" y="3" rx="1"/><rect width="7" height="9" x="14" y="12" rx="1"/><rect width="7" height="5" x="3" y="16" rx="1"/>',
  "kanban": '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M8 7v7"/><path d="M12 7v4"/><path d="M16 7v9"/>',
  "calendar-clock": '<path d="M21 7.5V6a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h3.5"/><path d="M16 2v4"/><path d="M8 2v4"/><path d="M3 10h5"/><path d="M17.5 17.5 16 16.3V14"/><circle cx="16" cy="16" r="6"/>',
  "bar-chart-3": '<path d="M3 3v18h18"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/>',
  "upload-cloud": '<path d="M4 14.899A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242"/><path d="M12 12v9"/><path d="m16 16-4-4-4 4"/>',
  "file-spreadsheet": '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z"/><path d="M14 2v4a2 2 0 0 0 2 2h4"/><path d="M8 13h2"/><path d="M14 13h2"/><path d="M8 17h2"/><path d="M14 17h2"/>',
  "bell": '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
  "menu": '<line x1="4" x2="20" y1="12" y2="12"/><line x1="4" x2="20" y1="6" y2="6"/><line x1="4" x2="20" y1="18" y2="18"/>',
  "x": '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
  "refresh-cw": '<path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/>',
  "upload": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" x2="12" y1="3" y2="15"/>',
  "download": '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" x2="12" y1="15" y2="3"/>',
  "plus": '<path d="M5 12h14"/><path d="M12 5v14"/>',
  "plus-circle": '<circle cx="12" cy="12" r="10"/><path d="M8 12h8"/><path d="M12 8v8"/>',
  "check": '<path d="M20 6 9 17l-5-5"/>',
  "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
  "alert-circle": '<circle cx="12" cy="12" r="10"/><line x1="12" x2="12" y1="8" y2="12"/><line x1="12" x2="12.01" y1="16" y2="16"/>',
  "trending-up": '<polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/>',
  "check-circle-2": '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
  "briefcase": '<rect width="20" height="14" x="2" y="7" rx="2" ry="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/>',
  "layers": '<path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z"/><path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65"/><path d="m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65"/>',
};

const STAGE_COLORS = {
  "New": "#A1A1AA",
  "Contacted": "#38BDF8",
  "Proposal Sent": "#8B5CF6",
  "Negotiation": "#F97316",
  "Closed-Won": "#22C55E",
  "Closed-Lost": "#EF4444",
};

const STAGE_SHORT = {
  "New": "New",
  "Contacted": "Contacted",
  "Proposal Sent": "Proposal",
  "Negotiation": "Negotiation",
  "Closed-Won": "Won",
  "Closed-Lost": "Lost",
};

const STAGE_BADGE_CLASS = {
  "New": "badge-neutral",
  "Contacted": "badge-purple",
  "Proposal Sent": "badge-purple",
  "Negotiation": "badge-orange",
  "Closed-Won": "badge-green",
  "Closed-Lost": "badge-danger",
};

const VIEW_TITLES = {
  overview: "Overview",
  pipeline: "Deal Pipeline",
  followups: "Follow-Ups",
  analytics: "Analytics",
  import: "Data Import & Export",
};

const state = {
  stages: [],
  services: [],
  deals: [],
  summary: null,
  followUps: [],
  activeDealId: null,
  activeView: "overview",
  searchQuery: "",
  stageFilter: "",
  sourceFilter: "",
  isDragging: false,
  dragDealId: null,
  pendingDeleteId: null,
  pendingCsvFile: null,
  lastFocusedEl: null,
};

const fmtINR = (v) => `₹${Math.round(Number(v || 0)).toLocaleString("en-IN")}`;
const fmtCompactINR = (v) => {
  const n = Number(v || 0);
  if (n >= 100000) return `₹${(n / 100000).toFixed(1)}L`;
  if (n >= 1000) return `₹${Math.round(n / 1000)}K`;
  return `₹${Math.round(n)}`;
};

function createIcon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  svg.setAttribute("aria-hidden", "true");
  svg.classList.add("lucide");
  svg.innerHTML = ICONS[name] || "";
  return svg;
}

function createSvgEl(tag, attrs = {}) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs)) {
    el.setAttribute(k, String(v));
  }
  return el;
}

function hydrateStaticIcons() {
  document.querySelectorAll("[data-icon]").forEach((el) => {
    const iconName = el.getAttribute("data-icon");
    if (iconName && ICONS[iconName]) {
      el.replaceChildren(createIcon(iconName));
    }
  });
}

function showToast(message, type = "info") {
  const container = document.getElementById("toast-container");
  const toast = document.createElement("div");
  toast.className = `toast toast-${type}`;
  toast.textContent = message;
  container.appendChild(toast);
  setTimeout(() => toast.remove(), 3800);
}

async function api(path, options = {}) {
  const res = await fetch(path, options);
  if (res.status === 401 && !path.startsWith("/api/admin/")) {
    showAuthGate("Admin sign-in required.");
  }
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err && err.detail) {
        detail = typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail);
      }
    } catch {
      // Ignore JSON error
    }
    throw new Error(detail);
  }
  return res.json();
}

function setLoadingState(loading) {
  for (const id of ["kpi-count", "kpi-weighted", "kpi-won", "kpi-open"]) {
    const el = document.getElementById(id);
    if (el) el.classList.toggle("skeleton", loading);
  }
}

async function checkHealth() {
  const label = document.getElementById("storage-label");
  const dot = document.querySelector("#storage-status .status-dot");
  try {
    const data = await api("/api/health");
    label.textContent = data.storage === "supabase-postgres" ? "Supabase Postgres" : "Local SQLite";
    dot.classList.remove("offline");
  } catch {
    label.textContent = "Backend Offline";
    dot.classList.add("offline");
  }
}

async function loadAll({ showLoader = false } = {}) {
  if (showLoader) setLoadingState(true);
  try {
    const [meta, deals, summary, followUps] = await Promise.all([
      api("/api/meta"),
      api("/api/deals"),
      api("/api/pipeline/summary"),
      api("/api/follow-ups"),
    ]);
    state.stages = meta.stages || [];
    state.services = meta.services || [];
    state.deals = Array.isArray(deals) ? deals : [];
    state.summary = summary;
    state.followUps = Array.isArray(followUps) ? followUps : [];
    document.getElementById("global-error").classList.add("hidden");
    renderAll();
  } catch (err) {
    document.getElementById("global-error-text").textContent = err.message;
    document.getElementById("global-error").classList.remove("hidden");
    showToast(err.message, "error");
  } finally {
    setLoadingState(false);
  }
}

function switchView(view) {
  if (!VIEW_TITLES[view]) view = "overview";
  state.activeView = view;
  document.getElementById("breadcrumb-current").textContent = VIEW_TITLES[view];

  for (const key of Object.keys(VIEW_TITLES)) {
    const el = document.getElementById(`view-${key}`);
    if (el) el.classList.toggle("hidden", key !== view);
  }

  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === view);
  });

  document.getElementById("sidebar").classList.remove("open");
  document.getElementById("sidebar-backdrop").classList.add("hidden");
}

function getFilteredDeals() {
  const q = state.searchQuery.trim().toLowerCase();
  const stg = state.stageFilter;
  const src = state.sourceFilter.toLowerCase();
  return state.deals.filter((d) => {
    if (stg && d.stage !== stg) return false;
    if (src && (d.source || "").toLowerCase() !== src) return false;
    if (!q) return true;
    return [d.lead_id, d.company, d.name, d.service_name, d.source, d.email]
      .join(" ")
      .toLowerCase()
      .includes(q);
  });
}

function getTodayIsoLocal() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function renderAll() {
  renderKPIs();
  renderNavAndNotifications();
  populateFilterDropdowns();
  populateServiceOptions();

  // Overview charts & tables
  renderRevenueChart();
  renderStageBarChart("chart-stages");
  renderPipelineDonut();
  renderSourceBars();
  renderRecentDeals();
  renderOverviewFollowUps();

  // Pipeline view
  renderBoard();

  // Follow-ups view
  renderFollowUpsBoard();

  // Analytics view
  renderAnalyticsView();
}

function renderKPIs() {
  const s = state.summary;
  if (!s) return;
  const openCount = state.deals.filter((d) => !["Closed-Won", "Closed-Lost"].includes(d.stage)).length;
  const wonCount = state.deals.filter((d) => d.stage === "Closed-Won").length;

  document.getElementById("kpi-count").textContent = String(s.total_deals ?? 0);
  document.getElementById("kpi-count-sub").textContent = `${openCount} active across open stages`;
  document.getElementById("kpi-weighted").textContent = fmtINR(s.weighted_pipeline_value);
  document.getElementById("kpi-won").textContent = fmtINR(s.closed_won_revenue);
  document.getElementById("kpi-won-sub").textContent = `${wonCount} deals won (tracked separately)`;
  document.getElementById("kpi-open").textContent = fmtINR(s.open_pipeline_value);
}

function renderNavAndNotifications() {
  document.getElementById("nav-badge-deals").textContent = String(state.deals.length);

  const urgent = state.followUps.filter((f) => f.status === "overdue" || f.status === "due_today");
  const fuBadge = document.getElementById("nav-badge-followups");
  fuBadge.textContent = String(urgent.length);
  fuBadge.classList.toggle("hidden", urgent.length === 0);

  document.getElementById("notif-dot").classList.toggle("hidden", urgent.length === 0);
  document.getElementById("notif-count-badge").textContent = String(urgent.length);

  const notifList = document.getElementById("notif-list");
  notifList.replaceChildren();
  if (!urgent.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state-box";
    empty.textContent = "No overdue or due-today follow-ups.";
    notifList.appendChild(empty);
    return;
  }

  for (const item of urgent.slice(0, 6)) {
    const row = document.createElement("button");
    row.type = "button";
    row.className = "mini-fu-card";
    row.style.cursor = "pointer";
    row.style.width = "100%";
    row.style.textAlign = "left";
    row.addEventListener("click", () => {
      document.getElementById("notif-popover").classList.add("hidden");
      openDrawer(item.deal_id, row);
    });

    const left = document.createElement("div");
    const t = document.createElement("div");
    t.className = "mini-fu-title";
    t.textContent = `${item.company} · ${item.name}`;
    const sub = document.createElement("div");
    sub.className = "mini-fu-sub";
    sub.style.color = item.status === "overdue" ? "#EF4444" : "#F97316";
    sub.textContent = item.status === "overdue" ? `${item.days_overdue}d overdue · ${item.follow_up_date}` : `Due today · ${item.follow_up_date}`;
    left.append(t, sub);

    row.appendChild(left);
    notifList.appendChild(row);
  }
}

function populateFilterDropdowns() {
  const stageSel = document.getElementById("stage-filter");
  const curStage = stageSel.value;
  stageSel.replaceChildren();
  const allStg = document.createElement("option");
  allStg.value = "";
  allStg.textContent = "Stage: All";
  stageSel.appendChild(allStg);
  for (const st of state.stages) {
    const opt = document.createElement("option");
    opt.value = st;
    opt.textContent = st;
    if (st === curStage) opt.selected = true;
    stageSel.appendChild(opt);
  }

  const srcSel = document.getElementById("source-filter");
  const curSrc = srcSel.value;
  const sources = Array.from(new Set(state.deals.map((d) => (d.source || "").trim()).filter(Boolean)))
    .sort((a, b) => a.localeCompare(b));
  srcSel.replaceChildren();
  const allSrc = document.createElement("option");
  allSrc.value = "";
  allSrc.textContent = "Source: All";
  srcSel.appendChild(allSrc);
  for (const src of sources) {
    const opt = document.createElement("option");
    opt.value = src;
    opt.textContent = src;
    if (src === curSrc) opt.selected = true;
    srcSel.appendChild(opt);
  }
}

function populateServiceOptions() {
  const select = document.getElementById("new-deal-service");
  const csvSelect = document.getElementById("csv-default-service");
  if (csvSelect && csvSelect.options.length === 0 && state.services.length) {
    for (const svc of state.services) {
      const opt = document.createElement("option");
      opt.value = svc.name;
      opt.textContent = svc.name;
      csvSelect.appendChild(opt);
    }
    csvSelect.addEventListener("click", (e) => e.stopPropagation());
  }
  if (!select || select.options.length > 0 || !state.services.length) return;

  for (const svc of state.services) {
    const opt = document.createElement("option");
    opt.value = svc.name;
    opt.textContent = `${svc.name} (~${fmtINR(svc.default_inr)})`;
    opt.dataset.defaultInr = String(svc.default_inr);
    select.appendChild(opt);
  }

  const valueInput = document.getElementById("new-deal-value");
  if (valueInput && !valueInput.value) {
    valueInput.value = String(state.services[0]?.default_inr || 75000);
  }

  select.addEventListener("change", () => {
    const chosen = select.options[select.selectedIndex];
    if (chosen?.dataset.defaultInr) valueInput.value = chosen.dataset.defaultInr;
  });
}

/* ==========================================================================
   Charts (SVG, Live Backend Data)
   ========================================================================== */

function renderRevenueChart() {
  const container = document.getElementById("chart-revenue");
  container.replaceChildren();
  if (!state.deals.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state-box";
    empty.textContent = "Add or import deals to view monthly revenue.";
    container.appendChild(empty);
    return;
  }

  const monthly = new Map();
  for (const d of state.deals) {
    const rawDate = (d.last_contact_date || d.created_at || "").slice(0, 7);
    const key = /^\d{4}-\d{2}$/.test(rawDate) ? rawDate : "Other";
    if (!monthly.has(key)) monthly.set(key, { key, pipeline: 0, won: 0 });
    const b = monthly.get(key);
    const val = Number(d.deal_value || 0);
    if (d.stage === "Closed-Won") b.won += val;
    else if (d.stage !== "Closed-Lost") b.pipeline += val;
  }

  const series = Array.from(monthly.values()).sort((a, b) => a.key.localeCompare(b.key));
  const w = 520;
  const h = 200;
  const pad = { top: 16, right: 18, bottom: 30, left: 52 };
  const plotW = w - pad.left - pad.right;
  const plotH = h - pad.top - pad.bottom;

  const maxVal = Math.max(1, ...series.map((s) => Math.max(s.pipeline, s.won)));
  const svg = createSvgEl("svg", { viewBox: `0 0 ${w} ${h}`, class: "chart-svg" });

  const defs = createSvgEl("defs");
  const grad = createSvgEl("linearGradient", { id: "rev-grad", x1: "0", y1: "0", x2: "0", y2: "1" });
  grad.appendChild(createSvgEl("stop", { offset: "0%", "stop-color": "#8B5CF6", "stop-opacity": "0.38" }));
  grad.appendChild(createSvgEl("stop", { offset: "100%", "stop-color": "#8B5CF6", "stop-opacity": "0.0" }));
  defs.appendChild(grad);
  svg.appendChild(defs);

  for (let i = 0; i <= 3; i++) {
    const y = pad.top + (plotH * i) / 3;
    svg.appendChild(createSvgEl("line", {
      x1: pad.left, y1: y, x2: w - pad.right, y2: y,
      stroke: "#2A2A32", "stroke-dasharray": "3 3",
    }));
    const lbl = createSvgEl("text", {
      x: pad.left - 8, y: y + 4, "text-anchor": "end", fill: "#737373", "font-size": "10.5",
    });
    lbl.textContent = fmtCompactINR(maxVal * (1 - i / 3));
    svg.appendChild(lbl);
  }

  const getX = (idx) => (series.length === 1 ? pad.left + plotW / 2 : pad.left + (idx * plotW) / (series.length - 1));
  const getY = (val) => pad.top + plotH - (val / maxVal) * plotH;

  const pipePts = series.map((s, i) => [getX(i), getY(s.pipeline)]);
  const wonPts = series.map((s, i) => [getX(i), getY(s.won)]);

  if (pipePts.length > 1) {
    const lineD = pipePts.map(([x, y], i) => `${i === 0 ? "M" : "L"}${x},${y}`).join(" ");
    const areaD = `${lineD} L${pipePts[pipePts.length - 1][0]},${pad.top + plotH} L${pipePts[0][0]},${pad.top + plotH} Z`;
    svg.appendChild(createSvgEl("path", { d: areaD, fill: "url(#rev-grad)" }));
    svg.appendChild(createSvgEl("path", { d: lineD, fill: "none", stroke: "#8B5CF6", "stroke-width": "2.5", "stroke-linecap": "round" }));

    const wonD = wonPts.map(([x, y], i) => `${i === 0 ? "M" : "L"}${x},${y}`).join(" ");
    svg.appendChild(createSvgEl("path", { d: wonD, fill: "none", stroke: "#22C55E", "stroke-width": "2", "stroke-linecap": "round" }));
  }

  const tooltip = document.createElement("div");
  tooltip.className = "chart-tooltip hidden";

  series.forEach((s, i) => {
    const x = getX(i);
    const py = getY(s.pipeline);
    const wy = getY(s.won);

    const xLbl = createSvgEl("text", { x, y: h - 8, "text-anchor": "middle", fill: "#A1A1AA", "font-size": "10.5" });
    xLbl.textContent = formatMonthLabel(s.key);
    svg.appendChild(xLbl);

    const pDot = createSvgEl("circle", { cx: x, cy: py, r: 4, fill: "#8B5CF6", stroke: "#19191F", "stroke-width": 2 });
    const wDot = createSvgEl("circle", { cx: x, cy: wy, r: 4, fill: "#22C55E", stroke: "#19191F", "stroke-width": 2 });
    const hit = createSvgEl("rect", { x: x - 24, y: pad.top, width: 48, height: plotH, fill: "transparent", style: "cursor:pointer" });

    hit.addEventListener("mouseenter", () => {
      tooltip.textContent = `${formatMonthLabel(s.key)} · Open ${fmtINR(s.pipeline)} · Won ${fmtINR(s.won)}`;
      tooltip.classList.remove("hidden");
      tooltip.style.left = `${Math.min(68, Math.max(8, (x / w) * 100 - 15))}%`;
      tooltip.style.top = "6px";
    });
    hit.addEventListener("mouseleave", () => tooltip.classList.add("hidden"));
    svg.append(pDot, wDot, hit);
  });

  container.append(svg, tooltip);
}

function formatMonthLabel(ym) {
  if (!/^\d{4}-\d{2}$/.test(ym)) return ym;
  const [y, m] = ym.split("-");
  return new Date(Number(y), Number(m) - 1, 1).toLocaleDateString("en-IN", { month: "short", year: "2-digit" });
}

function renderStageBarChart(containerId) {
  const container = document.getElementById(containerId);
  container.replaceChildren();
  const byStage = state.summary?.by_stage || [];
  if (!byStage.length) return;

  const w = 440;
  const h = 200;
  const pad = { top: 16, right: 12, bottom: 30, left: 44 };
  const plotW = w - pad.left - pad.right;
  const plotH = h - pad.top - pad.bottom;

  const maxCount = Math.max(1, ...byStage.map((s) => s.count));
  const maxWeighted = Math.max(1, ...byStage.map((s) => s.weighted_value));
  const svg = createSvgEl("svg", { viewBox: `0 0 ${w} ${h}`, class: "chart-svg" });

  for (let i = 0; i <= 3; i++) {
    const y = pad.top + (plotH * i) / 3;
    svg.appendChild(createSvgEl("line", {
      x1: pad.left, y1: y, x2: w - pad.right, y2: y,
      stroke: "#2A2A32", "stroke-dasharray": "3 3",
    }));
    const lbl = createSvgEl("text", { x: pad.left - 6, y: y + 4, "text-anchor": "end", fill: "#737373", "font-size": "10" });
    lbl.textContent = fmtCompactINR(maxWeighted * (1 - i / 3));
    svg.appendChild(lbl);
  }

  const tooltip = document.createElement("div");
  tooltip.className = "chart-tooltip hidden";

  const slotW = plotW / byStage.length;
  const barW = Math.min(15, slotW * 0.28);

  byStage.forEach((s, idx) => {
    const cx = pad.left + slotW * idx + slotW / 2;
    const weightH = Math.max(s.weighted_value > 0 ? 6 : 0, (s.weighted_value / maxWeighted) * plotH);
    const countH = Math.max(s.count > 0 ? 6 : 0, (s.count / maxCount) * plotH);

    const bPurple = createSvgEl("rect", {
      x: cx - barW - 2, y: pad.top + plotH - weightH, width: barW, height: weightH, rx: 4, fill: "#8B5CF6",
    });
    const bOrange = createSvgEl("rect", {
      x: cx + 2, y: pad.top + plotH - countH, width: barW, height: countH, rx: 4, fill: "#F97316",
    });

    const lbl = createSvgEl("text", { x: cx, y: h - 8, "text-anchor": "middle", fill: "#A1A1AA", "font-size": "10" });
    lbl.textContent = STAGE_SHORT[s.stage] || s.stage;

    const hit = createSvgEl("rect", { x: cx - slotW / 2, y: pad.top, width: slotW, height: plotH, fill: "transparent", style: "cursor:pointer" });
    hit.addEventListener("mouseenter", () => {
      tooltip.textContent = `${s.stage}: ${s.count} deals · Weighted ${fmtINR(s.weighted_value)}`;
      tooltip.classList.remove("hidden");
      tooltip.style.left = `${Math.min(62, Math.max(6, (cx / w) * 100 - 18))}%`;
      tooltip.style.top = "6px";
    });
    hit.addEventListener("mouseleave", () => tooltip.classList.add("hidden"));

    svg.append(bPurple, bOrange, lbl, hit);
  });

  container.append(svg, tooltip);
}

function renderPipelineDonut() {
  const container = document.getElementById("chart-donut");
  container.replaceChildren();
  const byStage = state.summary?.by_stage || [];
  const totalCount = byStage.reduce((acc, s) => acc + Number(s.count || 0), 0);
  document.getElementById("donut-sub").textContent = `${totalCount} deals across ${byStage.length} stages`;

  if (totalCount === 0) {
    const empty = document.createElement("div");
    empty.className = "empty-state-box";
    empty.style.gridColumn = "1 / -1";
    empty.textContent = "No deals in pipeline yet.";
    container.appendChild(empty);
    return;
  }

  const wrap = document.createElement("div");
  wrap.className = "donut-svg-wrap";

  const size = 156;
  const r = 56;
  const circ = 2 * Math.PI * r;
  const svg = createSvgEl("svg", { viewBox: `0 0 ${size} ${size}`, width: size, height: size });
  svg.appendChild(createSvgEl("circle", { cx: size / 2, cy: size / 2, r, fill: "none", stroke: "#202027", "stroke-width": 18 }));

  let offset = 0;
  for (const s of byStage) {
    if (!s.count) continue;
    const segLen = (s.count / totalCount) * circ;
    svg.appendChild(createSvgEl("circle", {
      cx: size / 2, cy: size / 2, r, fill: "none",
      stroke: STAGE_COLORS[s.stage] || "#8B5CF6",
      "stroke-width": 18,
      "stroke-dasharray": `${segLen} ${circ - segLen}`,
      "stroke-dashoffset": -offset,
      transform: `rotate(-90 ${size / 2} ${size / 2})`,
    }));
    offset += segLen;
  }

  const center = document.createElement("div");
  center.className = "donut-center";
  const cv = document.createElement("div");
  cv.className = "donut-center-val";
  cv.textContent = String(totalCount);
  const cl = document.createElement("div");
  cl.className = "donut-center-lbl";
  cl.textContent = "Deals";
  center.append(cv, cl);
  wrap.append(svg, center);

  const legend = document.createElement("div");
  legend.className = "donut-legend";
  for (const s of byStage) {
    const row = document.createElement("div");
    row.className = "donut-legend-row";
    const left = document.createElement("div");
    left.className = "donut-legend-left";
    const dot = document.createElement("span");
    dot.className = "dot";
    dot.style.background = STAGE_COLORS[s.stage] || "#8B5CF6";
    const name = document.createElement("span");
    name.textContent = STAGE_SHORT[s.stage] || s.stage;
    left.append(dot, name);
    const val = document.createElement("span");
    val.className = "donut-legend-val";
    val.textContent = String(s.count);
    row.append(left, val);
    legend.appendChild(row);
  }

  container.append(wrap, legend);
}

function renderSourceBars() {
  const list = document.getElementById("source-bars-list");
  list.replaceChildren();
  const rows = state.summary?.by_source || [];
  if (!rows.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state-box";
    empty.textContent = "No source data yet.";
    list.appendChild(empty);
    return;
  }

  rows.slice(0, 5).forEach((s, idx) => {
    const item = document.createElement("div");
    item.className = "source-bar-item";

    const head = document.createElement("div");
    head.className = "source-bar-head";
    const name = document.createElement("span");
    name.className = "source-bar-name";
    name.textContent = s.source;
    const meta = document.createElement("div");
    meta.className = "source-bar-meta";
    const conv = document.createElement("span");
    conv.textContent = `${s.conversion_rate}% conv.`;
    const rev = document.createElement("strong");
    rev.textContent = fmtINR(s.won_revenue);
    meta.append(conv, rev);
    head.append(name, meta);

    const track = document.createElement("div");
    track.className = "progress-track";
    const fill = document.createElement("div");
    fill.className = `progress-fill ${idx === 1 ? "fill-orange" : "fill-purple"}`;
    fill.style.width = `${Math.max(4, Math.min(100, Number(s.conversion_rate || 0)))}%`;
    track.appendChild(fill);

    item.append(head, track);
    list.appendChild(item);
  });
}

function renderRecentDeals() {
  const tbody = document.getElementById("recent-deals-tbody");
  tbody.replaceChildren();
  const recent = getFilteredDeals().slice(0, 5);
  if (!recent.length) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 6;
    td.className = "empty-state-box";
    td.textContent = "No matching deals.";
    tr.appendChild(td);
    tbody.appendChild(tr);
    return;
  }

  const today = getTodayIsoLocal();
  for (const d of recent) {
    const tr = document.createElement("tr");
    tr.addEventListener("click", () => openDrawer(d.id, tr));

    const tdComp = document.createElement("td");
    const strong = document.createElement("strong");
    strong.textContent = d.company;
    tdComp.appendChild(strong);

    const tdName = document.createElement("td");
    tdName.style.color = "var(--text-secondary)";
    tdName.textContent = d.name;

    const tdVal = document.createElement("td");
    tdVal.className = "num";
    tdVal.textContent = fmtINR(d.deal_value);

    const tdStage = document.createElement("td");
    const badge = document.createElement("span");
    badge.className = `badge ${STAGE_BADGE_CLASS[d.stage] || "badge-neutral"}`;
    badge.textContent = d.stage;
    tdStage.appendChild(badge);

    const tdScore = document.createElement("td");
    tdScore.className = "num";
    tdScore.style.color = d.lead_score >= 70 ? "var(--violet)" : "var(--text-secondary)";
    tdScore.style.fontWeight = "600";
    tdScore.textContent = String(d.lead_score);

    const tdFu = document.createElement("td");
    if (d.stage === "Closed-Won") {
      tdFu.textContent = "Done";
      tdFu.style.color = "var(--success)";
    } else if (d.follow_up_date) {
      tdFu.textContent = d.follow_up_date;
      if (d.follow_up_date < today) tdFu.style.color = "var(--danger)";
      else if (d.follow_up_date === today) tdFu.style.color = "var(--orange)";
    } else {
      tdFu.textContent = "—";
      tdFu.style.color = "var(--text-muted)";
    }

    tr.append(tdComp, tdName, tdVal, tdStage, tdScore, tdFu);
    tbody.appendChild(tr);
  }
}

function renderOverviewFollowUps() {
  const list = document.getElementById("overview-followups");
  list.replaceChildren();
  const items = state.followUps.slice(0, 4);

  if (!items.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state-box";
    empty.textContent = "No scheduled follow-ups.";
    list.appendChild(empty);
    return;
  }

  for (const item of items) {
    const card = document.createElement("div");
    card.className = "mini-fu-card";

    const left = document.createElement("div");
    const title = document.createElement("div");
    title.className = "mini-fu-title";
    title.textContent = `${item.name} · ${item.company}`;
    const sub = document.createElement("div");
    sub.className = "mini-fu-sub";
    if (item.status === "overdue") {
      sub.style.color = "var(--danger)";
      sub.textContent = `${item.days_overdue}d overdue · ${item.follow_up_date}`;
    } else if (item.status === "due_today") {
      sub.style.color = "var(--orange)";
      sub.textContent = `Due today · ${item.follow_up_date}`;
    } else {
      sub.style.color = "var(--text-secondary)";
      sub.textContent = `Upcoming · ${item.follow_up_date}`;
    }
    left.append(title, sub);

    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn btn-secondary btn-sm";
    btn.textContent = item.status === "upcoming" ? "Review" : "Draft";
    btn.addEventListener("click", () => openDrawer(item.deal_id, btn));

    card.append(left, btn);
    list.appendChild(card);
  }
}

/* ==========================================================================
   View 2: Kanban Pipeline
   ========================================================================== */

function renderBoard() {
  const board = document.getElementById("kanban-board");
  board.replaceChildren();

  const filtered = getFilteredDeals();
  const totalFilteredVal = filtered.reduce((acc, d) => acc + Number(d.deal_value || 0), 0);
  document.getElementById("pipeline-meta-pill").textContent = `${filtered.length} deals · ${fmtINR(totalFilteredVal)} total`;

  const stageStats = Object.fromEntries((state.summary?.by_stage || []).map((item) => [item.stage, item]));
  const today = getTodayIsoLocal();

  for (const stage of state.stages) {
    if (state.stageFilter && state.stageFilter !== stage) continue;

    const col = document.createElement("div");
    col.className = "kanban-col";
    col.dataset.stage = stage;

    col.addEventListener("dragover", (e) => {
      e.preventDefault();
      col.classList.add("drag-over");
    });
    col.addEventListener("dragleave", (e) => {
      if (!col.contains(e.relatedTarget)) col.classList.remove("drag-over");
    });
    col.addEventListener("drop", async (e) => {
      e.preventDefault();
      col.classList.remove("drag-over");
      const dealId = Number(e.dataTransfer.getData("text/plain") || state.dragDealId);
      if (!dealId) return;
      const deal = state.deals.find((d) => d.id === dealId);
      if (!deal || deal.stage === stage) return;
      await moveDealStage(dealId, stage);
    });

    const info = stageStats[stage] || { probability: 0, count: 0, raw_value: 0, weighted_value: 0 };
    const stageDeals = filtered.filter((d) => d.stage === stage);

    const header = document.createElement("div");
    header.className = "col-header";

    const left = document.createElement("div");
    left.className = "col-head-left";
    const dot = document.createElement("span");
    dot.className = "dot";
    dot.style.background = STAGE_COLORS[stage] || "#8B5CF6";
    const name = document.createElement("span");
    name.className = "col-name";
    name.textContent = stage;
    const count = document.createElement("span");
    count.className = "col-count-pill";
    count.textContent = String(stageDeals.length);
    left.append(dot, name, count);

    const val = document.createElement("span");
    val.className = "col-val";
    val.textContent = `${fmtINR(info.weighted_value)} (${Math.round(info.probability * 100)}%)`;

    header.append(left, val);
    col.appendChild(header);

    const cardsWrap = document.createElement("div");
    cardsWrap.className = "col-cards";

    if (!stageDeals.length) {
      const empty = document.createElement("div");
      empty.className = "empty-state-box";
      empty.textContent = "No deals in this stage";
      cardsWrap.appendChild(empty);
    } else {
      for (const deal of stageDeals) {
        cardsWrap.appendChild(buildDealCard(deal, today));
      }
    }

    const addBtn = document.createElement("button");
    addBtn.type = "button";
    addBtn.className = "col-add-btn";
    addBtn.textContent = "+ Add deal";
    addBtn.addEventListener("click", () => openNewDealModal(stage));

    col.append(cardsWrap, addBtn);
    board.appendChild(col);
  }
}

function buildDealCard(deal, today) {
  const card = document.createElement("article");
  card.className = "deal-card";
  card.draggable = true;
  card.tabIndex = 0;

  card.addEventListener("dragstart", (e) => {
    state.isDragging = true;
    state.dragDealId = deal.id;
    card.classList.add("dragging");
    e.dataTransfer.effectAllowed = "move";
    e.dataTransfer.setData("text/plain", String(deal.id));
  });
  card.addEventListener("dragend", () => {
    card.classList.remove("dragging");
    state.dragDealId = null;
    setTimeout(() => { state.isDragging = false; }, 60);
  });
  card.addEventListener("click", () => {
    if (!state.isDragging) openDrawer(deal.id, card);
  });
  card.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      openDrawer(deal.id, card);
    }
  });

  const top = document.createElement("div");
  top.className = "deal-top";
  const comp = document.createElement("div");
  comp.className = "deal-company";
  comp.textContent = deal.company;
  const score = document.createElement("span");
  score.className = deal.lead_score >= 70 ? "score-pill score-hot" : deal.lead_score <= 30 ? "score-pill score-cold" : "score-pill";
  score.textContent = String(deal.lead_score);
  top.append(comp, score);

  const contact = document.createElement("div");
  contact.className = "deal-contact";
  contact.textContent = deal.name;

  const service = document.createElement("div");
  service.className = "deal-service-bar";
  service.textContent = deal.service_name;

  const bottom = document.createElement("div");
  bottom.className = "deal-bottom";
  const val = document.createElement("span");
  val.className = "deal-value";
  val.textContent = fmtINR(deal.deal_value);

  const fu = document.createElement("span");
  fu.className = "deal-fu-text";
  const isClosed = ["Closed-Won", "Closed-Lost"].includes(deal.stage);
  if (deal.follow_up_date) {
    if (!isClosed && deal.follow_up_date < today) {
      fu.classList.add("is-overdue");
      fu.textContent = `Overdue (${deal.follow_up_date})`;
    } else if (!isClosed && deal.follow_up_date === today) {
      fu.classList.add("is-today");
      fu.textContent = "Due today";
    } else {
      fu.textContent = deal.follow_up_date;
    }
  } else {
    fu.textContent = deal.source;
  }
  bottom.append(val, fu);

  const select = document.createElement("select");
  select.className = "stage-select";
  select.setAttribute("aria-label", `Change stage for ${deal.company}`);
  for (const st of state.stages) {
    const opt = document.createElement("option");
    opt.value = st;
    opt.textContent = st;
    if (st === deal.stage) opt.selected = true;
    select.appendChild(opt);
  }
  select.addEventListener("click", (e) => e.stopPropagation());
  select.addEventListener("keydown", (e) => e.stopPropagation());
  select.addEventListener("change", async (e) => {
    if (e.target.value !== deal.stage) {
      select.disabled = true;
      await moveDealStage(deal.id, e.target.value);
      select.disabled = false;
    }
  });

  card.append(top, contact, service, bottom, select);
  return card;
}

/* ==========================================================================
   View 3: Follow-Up Management Board
   ========================================================================== */

function renderFollowUpsBoard() {
  const dealMap = new Map(state.deals.map((d) => [d.id, d]));
  const overdue = state.followUps.filter((f) => f.status === "overdue");
  const today = state.followUps.filter((f) => f.status === "due_today");
  const upcoming = state.followUps.filter((f) => f.status === "upcoming");
  const completed = state.deals.filter((d) => d.stage === "Closed-Won");

  document.getElementById("fu-summary-overdue").textContent = `${overdue.length} Overdue`;
  document.getElementById("fu-summary-today").textContent = `${today.length} Due Today`;
  document.getElementById("fu-count-overdue").textContent = String(overdue.length);
  document.getElementById("fu-count-today").textContent = String(today.length);
  document.getElementById("fu-count-upcoming").textContent = String(upcoming.length);
  document.getElementById("fu-count-completed").textContent = String(completed.length);

  fillFuCol("fu-col-overdue", overdue, dealMap, "overdue");
  fillFuCol("fu-col-today", today, dealMap, "today");
  fillFuCol("fu-col-upcoming", upcoming, dealMap, "upcoming");

  const compEl = document.getElementById("fu-col-completed");
  compEl.replaceChildren();
  if (!completed.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state-box";
    empty.textContent = "No Closed-Won deals yet.";
    compEl.appendChild(empty);
  } else {
    for (const d of completed) {
      const card = document.createElement("div");
      card.className = "fu-card";
      card.innerHTML = "";

      const top = document.createElement("div");
      top.className = "fu-card-top";
      const left = document.createElement("div");
      const comp = document.createElement("div");
      comp.className = "fu-card-company";
      comp.textContent = d.company;
      const con = document.createElement("div");
      con.className = "fu-card-contact";
      con.textContent = d.name;
      left.append(comp, con);

      const badge = document.createElement("span");
      badge.className = "badge badge-green";
      badge.textContent = "Done";
      top.append(left, badge);

      const meta = document.createElement("div");
      meta.className = "fu-card-meta";
      const val = document.createElement("span");
      val.textContent = `${fmtINR(d.deal_value)} · Closed-Won`;
      meta.appendChild(val);

      const foot = document.createElement("div");
      foot.className = "fu-card-foot";
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-secondary btn-sm";
      btn.textContent = "Open";
      btn.addEventListener("click", () => openDrawer(d.id, btn));
      foot.appendChild(btn);

      card.append(top, meta, foot);
      compEl.appendChild(card);
    }
  }
}

function fillFuCol(elId, items, dealMap, kind) {
  const container = document.getElementById(elId);
  container.replaceChildren();
  if (!items.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state-box";
    empty.textContent = "No items in this queue.";
    container.appendChild(empty);
    return;
  }

  for (const item of items) {
    const deal = dealMap.get(item.deal_id);
    const card = document.createElement("div");
    card.className = `fu-card ${kind === "overdue" ? "fu-card-overdue" : kind === "today" ? "fu-card-today" : ""}`;

    const top = document.createElement("div");
    top.className = "fu-card-top";
    const left = document.createElement("div");
    const comp = document.createElement("div");
    comp.className = "fu-card-company";
    comp.textContent = item.company;
    const con = document.createElement("div");
    con.className = "fu-card-contact";
    con.textContent = item.name;
    left.append(comp, con);

    const badge = document.createElement("span");
    if (kind === "overdue") {
      badge.className = "badge badge-danger";
      badge.textContent = `${item.days_overdue}d overdue`;
    } else if (kind === "today") {
      badge.className = "badge badge-orange";
      badge.textContent = "Due today";
    } else {
      badge.className = "badge badge-purple";
      badge.textContent = item.follow_up_date;
    }
    top.append(left, badge);

    const meta = document.createElement("div");
    meta.className = "fu-card-meta";
    const leftMeta = document.createElement("span");
    leftMeta.textContent = `${deal ? fmtINR(deal.deal_value) : "—"} · ${item.stage}`;
    const priority = document.createElement("span");
    const score = deal?.lead_score ?? 0;
    priority.textContent = score >= 75 ? "High" : score >= 45 ? "Medium" : "Low";
    priority.style.color = score >= 75 ? "var(--orange)" : "var(--text-secondary)";
    meta.append(leftMeta, priority);

    const foot = document.createElement("div");
    foot.className = "fu-card-foot";
    const dt = document.createElement("span");
    dt.className = "deal-fu-text";
    dt.textContent = item.follow_up_date;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = kind === "today" ? "btn btn-primary btn-sm" : "btn btn-secondary btn-sm";
    btn.textContent = kind === "upcoming" ? "Open" : "Draft";
    btn.addEventListener("click", () => openDrawer(item.deal_id, btn));
    foot.append(dt, btn);

    card.append(top, meta, foot);
    container.appendChild(card);
  }
}

/* ==========================================================================
   View 4: Sales Analytics
   ========================================================================== */

function renderAnalyticsView() {
  const s = state.summary;
  if (!s) return;

  const wonDeals = state.deals.filter((d) => d.stage === "Closed-Won").length;
  const winRate = s.total_deals ? ((wonDeals / s.total_deals) * 100).toFixed(1) : "0.0";
  const totalValue = state.deals.reduce((acc, d) => acc + Number(d.deal_value || 0), 0);
  const avgValue = s.total_deals ? totalValue / s.total_deals : 0;

  document.getElementById("an-kpi-won").textContent = fmtINR(s.closed_won_revenue);
  document.getElementById("an-kpi-weighted").textContent = fmtINR(s.weighted_pipeline_value);
  document.getElementById("an-kpi-winrate").textContent = `${winRate}%`;
  document.getElementById("an-kpi-total").textContent = String(s.total_deals);
  document.getElementById("an-kpi-avg").textContent = `Avg ${fmtCompactINR(avgValue)}`;

  // Conversion Funnel
  const funnelEl = document.getElementById("analytics-funnel");
  funnelEl.replaceChildren();
  const byStage = s.by_stage || [];
  const total = Math.max(1, s.total_deals || 0);

  for (const st of byStage) {
    if (st.stage === "Closed-Lost") continue;
    const pct = Math.round((st.count / total) * 100);
    const row = document.createElement("div");
    row.className = "funnel-row";

    const head = document.createElement("div");
    head.className = "funnel-head";
    const lbl = document.createElement("span");
    lbl.className = "funnel-label";
    lbl.textContent = `${st.stage} (${pct}%)`;
    const cnt = document.createElement("span");
    cnt.className = "funnel-count";
    cnt.textContent = `${st.count} deals`;
    head.append(lbl, cnt);

    const track = document.createElement("div");
    track.className = "progress-track";
    const fill = document.createElement("div");
    fill.className = "progress-fill";
    fill.style.width = `${Math.max(4, pct)}%`;
    fill.style.background = STAGE_COLORS[st.stage] || "#8B5CF6";
    track.appendChild(fill);

    row.append(head, track);
    funnelEl.appendChild(row);
  }

  renderStageBarChart("analytics-stage-bars");

  // Source Breakdown Table
  const tbody = document.getElementById("source-tbody");
  tbody.replaceChildren();
  const rows = s.by_source || [];
  if (!rows.length) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 5;
    td.className = "empty-state-box";
    td.textContent = "No source data yet.";
    tr.appendChild(td);
    tbody.appendChild(tr);
    return;
  }

  for (const src of rows) {
    const tr = document.createElement("tr");
    const cells = [
      { text: src.source, num: false, bold: true },
      { text: String(src.total_deals), num: true },
      { text: String(src.won_deals), num: true },
      { text: `${src.conversion_rate}%`, num: true, color: src.conversion_rate >= 35 ? "var(--success)" : "var(--violet)" },
      { text: fmtINR(src.won_revenue), num: true, bold: true },
    ];
    for (const c of cells) {
      const td = document.createElement("td");
      if (c.num) td.className = "num";
      if (c.bold) td.style.fontWeight = "600";
      if (c.color) td.style.color = c.color;
      td.textContent = c.text;
      tr.appendChild(td);
    }
    tbody.appendChild(tr);
  }
}

/* ==========================================================================
   Deal Drawer & Mutations
   ========================================================================== */

async function moveDealStage(dealId, newStage) {
  try {
    await api(`/api/deals/${dealId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ stage: newStage }),
    });
    showToast(`Deal moved to ${newStage}`, "success");
    await loadAll();
    if (state.activeDealId === dealId) populateDrawer(dealId);
  } catch (err) {
    showToast(err.message, "error");
    await loadAll();
  }
}

function populateDrawer(dealId) {
  const deal = state.deals.find((d) => d.id === dealId);
  if (!deal) return false;

  state.activeDealId = dealId;
  state.pendingDeleteId = null;
  document.getElementById("btn-delete-deal").textContent = "Delete Deal";

  document.getElementById("drawer-title").textContent = deal.company;
  const stageBadge = document.getElementById("drawer-stage-badge");
  stageBadge.textContent = deal.stage;
  stageBadge.className = `badge ${STAGE_BADGE_CLASS[deal.stage] || "badge-purple"}`;
  document.getElementById("drawer-lead-id").textContent = deal.lead_id;
  document.getElementById("drawer-contact-sub").textContent = deal.name || "—";
  document.getElementById("drawer-value-sub").textContent = fmtINR(deal.deal_value);

  const emailEl = document.getElementById("drawer-email");
  emailEl.replaceChildren();
  if (deal.email) {
    const a = document.createElement("a");
    a.href = `mailto:${deal.email}`;
    a.textContent = deal.email;
    emailEl.appendChild(a);
  } else {
    emailEl.textContent = "—";
  }

  const phoneEl = document.getElementById("drawer-phone");
  phoneEl.replaceChildren();
  if (deal.phone) {
    const a = document.createElement("a");
    a.href = `tel:${deal.phone}`;
    a.textContent = deal.phone;
    phoneEl.appendChild(a);
  } else {
    phoneEl.textContent = "—";
  }

  document.getElementById("drawer-source").textContent = deal.source || "—";
  document.getElementById("drawer-service").textContent = deal.service_name || "—";

  // Score ring & bars
  const b = deal.score_breakdown || { total: 0, deal_size: 0, recency: 0, engagement: 0 };
  const circ = 2 * Math.PI * 36; // 226.19
  const arcLen = (Math.min(100, Math.max(0, deal.lead_score)) / 100) * circ;
  document.getElementById("score-ring-arc").setAttribute("stroke-dasharray", `${arcLen} ${circ}`);
  document.getElementById("drawer-score-num").textContent = String(deal.lead_score);

  document.getElementById("score-size-val").textContent = `${b.deal_size} / 40`;
  document.getElementById("score-size-bar").style.width = `${(b.deal_size / 40) * 100}%`;
  document.getElementById("score-recency-val").textContent = `${b.recency} / 30`;
  document.getElementById("score-recency-bar").style.width = `${(b.recency / 30) * 100}%`;
  document.getElementById("score-engagement-val").textContent = `${b.engagement} / 30`;
  document.getElementById("score-engagement-bar").style.width = `${(b.engagement / 30) * 100}%`;

  const stageSel = document.getElementById("drawer-stage");
  stageSel.replaceChildren();
  for (const st of state.stages) {
    const opt = document.createElement("option");
    opt.value = st;
    opt.textContent = st;
    if (st === deal.stage) opt.selected = true;
    stageSel.appendChild(opt);
  }
  document.getElementById("drawer-followup").value = deal.follow_up_date || "";

  document.getElementById("draft-subject").value = "";
  document.getElementById("draft-body").value = "";
  document.getElementById("draft-mode-badge").classList.add("hidden");

  const timeline = document.getElementById("activity-list");
  timeline.replaceChildren();
  if (!deal.activities || !deal.activities.length) {
    const empty = document.createElement("li");
    empty.className = "empty-state-box";
    empty.textContent = "No activities logged yet.";
    timeline.appendChild(empty);
  } else {
    for (const act of deal.activities) {
      const li = document.createElement("li");
      li.className = "timeline-item";
      const head = document.createElement("div");
      head.className = "timeline-head";
      const tp = document.createElement("span");
      tp.className = "timeline-type";
      tp.textContent = act.activity_type;
      const tm = document.createElement("span");
      tm.className = "timeline-time";
      tm.textContent = formatTimestamp(act.created_at);
      head.append(tp, tm);
      const note = document.createElement("div");
      note.className = "timeline-note";
      note.textContent = act.note;
      li.append(head, note);
      timeline.appendChild(li);
    }
  }
  return true;
}

function formatTimestamp(iso) {
  if (!iso) return "";
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  return dt.toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
}

function openDrawer(dealId, triggerEl = null) {
  if (!populateDrawer(dealId)) return;
  state.lastFocusedEl = triggerEl || document.activeElement;
  const overlay = document.getElementById("deal-drawer");
  overlay.classList.remove("hidden");
  overlay.setAttribute("aria-hidden", "false");
  document.getElementById("btn-close-drawer").focus();
}

function closeDrawer() {
  state.activeDealId = null;
  state.pendingDeleteId = null;
  const overlay = document.getElementById("deal-drawer");
  overlay.classList.add("hidden");
  overlay.setAttribute("aria-hidden", "true");
  if (state.lastFocusedEl?.focus) state.lastFocusedEl.focus();
}

/* ==========================================================================
   Modals & CSV Import/Export
   ========================================================================== */

function openNewDealModal(defaultStage = "New") {
  state.lastFocusedEl = document.activeElement;
  document.getElementById("nd-stage").value = defaultStage;
  document.getElementById("new-deal-error").classList.add("hidden");
  const modal = document.getElementById("new-deal-modal");
  modal.classList.remove("hidden");
  modal.setAttribute("aria-hidden", "false");
  document.getElementById("nd-name").focus();
}

function closeNewDealModal() {
  const modal = document.getElementById("new-deal-modal");
  modal.classList.add("hidden");
  modal.setAttribute("aria-hidden", "true");
  if (state.lastFocusedEl?.focus) state.lastFocusedEl.focus();
}

async function handleCsvFileSelection(file) {
  const previewCard = document.getElementById("csv-preview-card");
  const warnBox = document.getElementById("csv-warn-box");
  const resBox = document.getElementById("csv-result-box");
  warnBox.classList.add("hidden");
  resBox.classList.add("hidden");

  if (!file || !file.name.toLowerCase().endsWith(".csv")) {
    showToast("Please select a valid .csv file", "error");
    return;
  }

  state.pendingCsvFile = file;
  const text = await file.text();
  const lines = text.split(/\r?\n/).filter((l) => l.trim().length > 0);
  const dataRows = Math.max(0, lines.length - 1);

  let invalid = 0;
  for (let i = 1; i < lines.length; i++) {
    const cols = lines[i].split(",");
    if (cols.length < 2 || !cols[0].trim() || !cols[1].trim()) invalid += 1;
  }
  const valid = Math.max(0, dataRows - invalid);
  const pct = dataRows > 0 ? Math.round((valid / dataRows) * 100) : 100;

  document.getElementById("csv-file-title").textContent = file.name;
  document.getElementById("csv-file-stats").textContent = `${dataRows} rows parsed · ${valid} valid · ${invalid} skipped`;
  document.getElementById("csv-ready-badge").textContent = `Ready to import ${valid} leads`;
  document.getElementById("csv-valid-pct").textContent = `${pct}%`;
  document.getElementById("csv-valid-bar").style.width = `${pct}%`;
  document.getElementById("btn-run-import").textContent = `Import ${valid} Valid Leads`;

  if (invalid > 0) {
    warnBox.textContent = `${invalid} row(s) missing required name or company and will be skipped.`;
    warnBox.classList.remove("hidden");
  }
  previewCard.classList.remove("hidden");
}

async function exportCsv(btn) {
  if (btn) btn.disabled = true;
  try {
    const res = await fetch("/api/leads/export");
    if (!res.ok) throw new Error(`Export failed (${res.status})`);
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "qwerty_nova_leads.csv";
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
    showToast("CSV exported", "success");
  } catch (err) {
    showToast(err.message, "error");
  } finally {
    if (btn) btn.disabled = false;
  }
}

/* ==========================================================================
   Event Wiring
   ========================================================================== */

function wireEvents() {
  // Sidebar & in-page view links
  document.querySelectorAll("[data-view]").forEach((el) => {
    el.addEventListener("click", (e) => {
      e.preventDefault();
      switchView(el.dataset.view);
    });
  });
  document.querySelectorAll("[data-go-view]").forEach((el) => {
    el.addEventListener("click", () => switchView(el.dataset.goView));
  });

  document.getElementById("btn-open-sidebar").addEventListener("click", () => {
    document.getElementById("sidebar").classList.add("open");
    document.getElementById("sidebar-backdrop").classList.remove("hidden");
  });
  const closeMobSidebar = () => {
    document.getElementById("sidebar").classList.remove("open");
    document.getElementById("sidebar-backdrop").classList.add("hidden");
  };
  document.getElementById("btn-close-sidebar").addEventListener("click", closeMobSidebar);
  document.getElementById("sidebar-backdrop").addEventListener("click", closeMobSidebar);

  // Notifications popover
  const notifBtn = document.getElementById("btn-notifications");
  const notifPop = document.getElementById("notif-popover");
  notifBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    const isHidden = notifPop.classList.toggle("hidden");
    notifBtn.setAttribute("aria-expanded", String(!isHidden));
  });
  document.addEventListener("click", (e) => {
    if (!notifPop.contains(e.target) && !notifBtn.contains(e.target)) {
      notifPop.classList.add("hidden");
      notifBtn.setAttribute("aria-expanded", "false");
    }
  });

  // Search & filters
  const searchInput = document.getElementById("search-input");
  const clearBtn = document.getElementById("btn-clear-search");
  const pipeFilter = document.getElementById("pipeline-filter-input");

  const syncSearch = (val) => {
    state.searchQuery = val;
    searchInput.value = val;
    pipeFilter.value = val;
    clearBtn.classList.toggle("hidden", !val);
    renderRecentDeals();
    renderBoard();
  };
  searchInput.addEventListener("input", () => syncSearch(searchInput.value));
  pipeFilter.addEventListener("input", () => syncSearch(pipeFilter.value));
  clearBtn.addEventListener("click", () => syncSearch(""));

  document.getElementById("stage-filter").addEventListener("change", (e) => {
    state.stageFilter = e.target.value;
    renderBoard();
  });
  document.getElementById("source-filter").addEventListener("change", (e) => {
    state.sourceFilter = e.target.value;
    renderBoard();
  });

  document.getElementById("btn-retry-load").addEventListener("click", () => {
    loadAll({ showLoader: true });
    checkHealth();
  });

  // Exports & Sync
  document.getElementById("btn-export-overview").addEventListener("click", (e) => exportCsv(e.currentTarget));
  document.getElementById("btn-export-pipeline").addEventListener("click", (e) => exportCsv(e.currentTarget));
  document.getElementById("btn-export-analytics").addEventListener("click", (e) => exportCsv(e.currentTarget));
  document.getElementById("btn-export-all").addEventListener("click", (e) => exportCsv(e.currentTarget));

  document.getElementById("btn-sync-1a").addEventListener("click", async () => {
    const btn = document.getElementById("btn-sync-1a");
    btn.disabled = true;
    try {
      const res = await api("/api/sync-quotes", { method: "POST" });
      showToast(`Synced ${res.synced} new quotes from Project 1A`, "success");
      await loadAll();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });

  // Drawer
  document.getElementById("btn-close-drawer").addEventListener("click", closeDrawer);
  document.getElementById("deal-drawer").addEventListener("click", (e) => {
    if (e.target.id === "deal-drawer") closeDrawer();
  });

  document.getElementById("btn-save-deal").addEventListener("click", async () => {
    if (!state.activeDealId) return;
    const btn = document.getElementById("btn-save-deal");
    btn.disabled = true;
    btn.textContent = "Saving...";
    try {
      await api(`/api/deals/${state.activeDealId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          stage: document.getElementById("drawer-stage").value,
          follow_up_date: document.getElementById("drawer-followup").value,
        }),
      });
      showToast("Deal updated", "success");
      await loadAll();
      populateDrawer(state.activeDealId);
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "Save Changes";
    }
  });

  document.getElementById("btn-delete-deal").addEventListener("click", async () => {
    if (!state.activeDealId) return;
    const btn = document.getElementById("btn-delete-deal");
    if (state.pendingDeleteId !== state.activeDealId) {
      state.pendingDeleteId = state.activeDealId;
      btn.textContent = "Confirm Delete?";
      return;
    }
    btn.disabled = true;
    try {
      await api(`/api/deals/${state.activeDealId}`, { method: "DELETE" });
      showToast("Deal deleted", "success");
      closeDrawer();
      await loadAll();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "Delete Deal";
      state.pendingDeleteId = null;
    }
  });

  document.getElementById("btn-gen-draft").addEventListener("click", async () => {
    if (!state.activeDealId) return;
    const btn = document.getElementById("btn-gen-draft");
    btn.disabled = true;
    try {
      const draft = await api(`/api/deals/${state.activeDealId}/draft-followup`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ template_type: document.getElementById("draft-template").value }),
      });
      document.getElementById("draft-subject").value = draft.subject || "";
      document.getElementById("draft-body").value = draft.body || "";
      const modeBadge = document.getElementById("draft-mode-badge");
      modeBadge.textContent = draft.mode === "gemini-ai" ? "Gemini AI" : "Template";
      modeBadge.className = draft.mode === "gemini-ai" ? "badge badge-green" : "badge badge-neutral";
      showToast("Draft generated", "success");
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });

  document.getElementById("btn-copy-draft").addEventListener("click", async () => {
    const sub = document.getElementById("draft-subject").value.trim();
    const body = document.getElementById("draft-body").value.trim();
    if (!sub && !body) {
      showToast("Generate a draft first", "error");
      return;
    }
    try {
      await navigator.clipboard.writeText(sub ? `Subject: ${sub}\n\n${body}` : body);
      showToast("Copied to clipboard", "success");
    } catch {
      showToast("Clipboard permission denied", "error");
    }
  });

  document.getElementById("activity-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!state.activeDealId) return;
    const noteInput = document.getElementById("activity-note");
    const note = noteInput.value.trim();
    if (!note) return;
    const btn = document.getElementById("btn-log-activity");
    btn.disabled = true;
    try {
      await api(`/api/deals/${state.activeDealId}/activities`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          activity_type: document.getElementById("activity-type").value,
          note,
        }),
      });
      noteInput.value = "";
      showToast("Activity logged & score refreshed", "success");
      await loadAll();
      populateDrawer(state.activeDealId);
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });

  // New Deal Modal
  document.getElementById("btn-new-deal").addEventListener("click", () => openNewDealModal("New"));
  document.getElementById("btn-close-modal").addEventListener("click", closeNewDealModal);
  document.getElementById("btn-cancel-modal").addEventListener("click", closeNewDealModal);
  document.getElementById("new-deal-modal").addEventListener("click", (e) => {
    if (e.target.id === "new-deal-modal") closeNewDealModal();
  });

  document.getElementById("new-deal-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const form = e.target;
    const errBox = document.getElementById("new-deal-error");
    errBox.classList.add("hidden");

    const data = Object.fromEntries(new FormData(form).entries());
    data.name = (data.name || "").trim();
    data.company = (data.company || "").trim();
    data.email = (data.email || "").trim();
    data.phone = (data.phone || "").trim();
    const val = Number(data.deal_value);

    if (!data.name || !data.company) {
      errBox.textContent = "Contact name and Company name are required.";
      errBox.classList.remove("hidden");
      return;
    }
    if (Number.isNaN(val) || val <= 0) {
      errBox.textContent = "Enter a deal value greater than ₹0.";
      errBox.classList.remove("hidden");
      return;
    }
    data.deal_value = val;

    const btn = document.getElementById("btn-submit-deal");
    btn.disabled = true;
    try {
      await api("/api/deals", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data),
      });
      form.reset();
      if (state.services.length) {
        document.getElementById("new-deal-value").value = String(state.services[0].default_inr);
      }
      closeNewDealModal();
      showToast(`Created deal for ${data.company}`, "success");
      await loadAll();
    } catch (err) {
      errBox.textContent = err.message;
      errBox.classList.remove("hidden");
    } finally {
      btn.disabled = false;
    }
  });

  // CSV Import View
  const dropzone = document.getElementById("csv-dropzone");
  const csvInput = document.getElementById("csv-upload");
  document.getElementById("btn-select-csv").addEventListener("click", (e) => {
    e.stopPropagation();
    csvInput.click();
  });
  dropzone.addEventListener("click", () => csvInput.click());
  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("drag-active");
  });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("drag-active"));
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("drag-active");
    if (e.dataTransfer.files?.[0]) handleCsvFileSelection(e.dataTransfer.files[0]);
  });
  csvInput.addEventListener("change", (e) => {
    if (e.target.files?.[0]) handleCsvFileSelection(e.target.files[0]);
  });

  document.getElementById("btn-download-template").addEventListener("click", (e) => {
    e.stopPropagation();
    const chosenService = document.getElementById("csv-default-service")?.value || "Business website";
    const sample =
      "name,company,email,phone,source,deal value,stage,last contact date,service_name\n" +
      `Neha Verma,Apex Manufacturing,neha@apexmfg.example,+91-98111-22001,Website,120000,New,2026-12-27,${chosenService}\n`;
    const blob = new Blob([sample], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "qwerty_nova_template.csv";
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  });

  document.getElementById("btn-clear-csv").addEventListener("click", () => {
    state.pendingCsvFile = null;
    csvInput.value = "";
    document.getElementById("csv-preview-card").classList.add("hidden");
  });

  document.getElementById("btn-run-import").addEventListener("click", async () => {
    if (!state.pendingCsvFile) return;
    const btn = document.getElementById("btn-run-import");
    const resBox = document.getElementById("csv-result-box");
    btn.disabled = true;
    try {
      const form = new FormData();
      form.append("file", state.pendingCsvFile);
      const chosenService = document.getElementById("csv-default-service")?.value;
      if (chosenService) form.append("default_service", chosenService);
      form.append("auto_convert_dates", "true");
      const res = await api("/api/leads/import", { method: "POST", body: form });
      const details = [];
      if (Array.isArray(res.errors)) {
        for (const e of res.errors.slice(0, 5)) {
          details.push(`Row ${e.row} (${e.field}): ${e.message}`);
        }
      }
      if (Array.isArray(res.warnings)) {
        for (const w of res.warnings.slice(0, 3)) {
          details.push(`Row ${w.row} (${w.field}): ${w.message}`);
        }
      }
      resBox.textContent = `Imported ${res.imported} leads (${res.skipped} skipped).` + (details.length ? ` — ${details.join(" | ")}` : "");
      resBox.classList.remove("hidden");
      showToast(
        res.imported > 0 ? `Imported ${res.imported} leads` : `0 leads imported (${res.skipped} skipped)`,
        res.imported > 0 ? "success" : "error"
      );
      await loadAll();
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });

  // Escape key
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (!document.getElementById("new-deal-modal").classList.contains("hidden")) closeNewDealModal();
    else if (!document.getElementById("deal-drawer").classList.contains("hidden")) closeDrawer();
    else if (!notifPop.classList.contains("hidden")) notifPop.classList.add("hidden");
  });

  document.getElementById("auth-login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = document.getElementById("auth-error");
    errEl.classList.add("hidden");
    const identifier = document.getElementById("auth-identifier").value.trim();
    const password = document.getElementById("auth-password").value;
    if (!identifier || !password) {
      errEl.textContent = "Enter your admin username/email and password.";
      errEl.classList.remove("hidden");
      return;
    }
    try {
      const sess = await api("/api/admin/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ identifier, password }),
      });
      onAuthenticated(sess);
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    }
  });

  document.getElementById("btn-logout").addEventListener("click", async () => {
    await fetch("/api/admin/logout", { method: "POST" });
    showAuthGate("");
  });
}

function showAuthGate(message = "") {
  document.getElementById("app-shell").classList.add("hidden");
  const gate = document.getElementById("auth-gate");
  const errEl = document.getElementById("auth-error");
  gate.classList.remove("hidden");
  if (message) {
    errEl.textContent = message;
    errEl.classList.remove("hidden");
  } else {
    errEl.classList.add("hidden");
  }
}

function onAuthenticated(sess) {
  document.getElementById("auth-gate").classList.add("hidden");
  document.getElementById("app-shell").classList.remove("hidden");
  document.getElementById("auth-password").value = "";
  const name = sess.name || sess.username || sess.email || "Admin";
  document.getElementById("admin-user-name").textContent = name;
  document.getElementById("admin-user-role").textContent = sess.email || "Administrator";
  const initials = name.split(/\s+/).map((w) => w[0]).join("").slice(0, 2).toUpperCase() || "AD";
  document.getElementById("admin-user-avatar").textContent = initials;
  loadAll({ showLoader: true });
}

function initGoogleSignIn(clientId) {
  if (!clientId) return;
  const section = document.getElementById("google-auth-section");
  const container = document.getElementById("google-signin-btn");
  section.classList.remove("hidden");

  const renderBtn = () => {
    if (!window.google?.accounts?.id) return false;
    window.google.accounts.id.initialize({
      client_id: clientId,
      callback: async (response) => {
        const errEl = document.getElementById("auth-error");
        errEl.classList.add("hidden");
        try {
          const sess = await api("/api/admin/google", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ credential: response.credential }),
          });
          onAuthenticated(sess);
        } catch (err) {
          errEl.textContent = err.message;
          errEl.classList.remove("hidden");
        }
      },
    });
    container.innerHTML = "";
    window.google.accounts.id.renderButton(container, {
      theme: "filled_black",
      size: "large",
      width: 340,
      text: "continue_with",
    });
    return true;
  };

  if (!renderBtn()) {
    const timer = setInterval(() => {
      if (renderBtn()) clearInterval(timer);
    }, 250);
    setTimeout(() => clearInterval(timer), 6000);
  }
}

async function bootstrapApp() {
  hydrateStaticIcons();
  wireEvents();
  checkHealth();
  try {
    const [sess, cfg] = await Promise.all([
      api("/api/admin/session"),
      api("/api/admin/config"),
    ]);
    initGoogleSignIn(cfg.googleClientId);
    if (sess.authenticated) {
      onAuthenticated(sess);
    } else {
      showAuthGate("");
    }
  } catch (err) {
    showAuthGate(err.message);
  }
}

bootstrapApp();
