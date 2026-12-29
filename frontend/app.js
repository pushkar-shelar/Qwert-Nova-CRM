const state = {
  stages: [],
  services: [],
  deals: [],
  followUps: [],
  summary: null,
  activeDealId: null,
};

const MAX_FEEDBACK_ITEMS = 20;
let statusTimer = null;

const fmtINR = (n) => `₹${Number(n || 0).toLocaleString("en-IN")}`;

function setStatus(msg, tone = "success", { persist = false } = {}) {
  const el = document.getElementById("status-msg");
  if (statusTimer) {
    clearTimeout(statusTimer);
    statusTimer = null;
  }
  el.classList.remove("is-info", "is-warning", "is-error");
  if (tone === "info" || tone === "warning" || tone === "error") {
    el.classList.add(`is-${tone}`);
  }
  el.textContent = msg;
  const shouldAutoClear = Boolean(msg) && !persist && tone === "success";
  if (shouldAutoClear) {
    statusTimer = setTimeout(() => {
      if (el.textContent === msg) el.textContent = "";
      statusTimer = null;
    }, 3500);
  }
}

function formatApiErrorDetail(detail, status) {
  if (typeof detail === "string" && detail.trim()) {
    return detail.trim();
  }
  if (Array.isArray(detail) && detail.length) {
    return detail
      .map((item) => {
        if (typeof item === "string") return item;
        if (item && typeof item === "object") {
          const loc = Array.isArray(item.loc)
            ? item.loc.filter((part) => part !== "body").join(".")
            : "";
          const msg =
            typeof item.msg === "string"
              ? item.msg
              : typeof item.message === "string"
                ? item.message
                : JSON.stringify(item);
          return loc ? `${loc}: ${msg}` : msg;
        }
        return String(item);
      })
      .join("; ");
  }
  if (detail && typeof detail === "object") {
    if (typeof detail.message === "string" && detail.message.trim()) {
      return detail.message.trim();
    }
    try {
      return JSON.stringify(detail);
    } catch {
      return `Request failed (${status})`;
    }
  }
  return `Request failed (${status})`;
}

async function api(path, options = {}) {
  const res = await fetch(path, options);
  if (!res.ok) {
    const err = await res.json().catch(() => null);
    throw new Error(formatApiErrorDetail(err?.detail, res.status));
  }
  return res.json();
}

function formatImportFeedbackItem(item) {
  if (typeof item === "string") return item;
  if (item && typeof item === "object") {
    const parts = [];
    if (item.row !== undefined && item.row !== null && item.row !== "") {
      parts.push(`Row ${item.row}`);
    }
    if (item.field) {
      parts.push(`(${item.field})`);
    }
    const prefix = parts.length ? `${parts.join(" ")}: ` : "";
    const message =
      typeof item.message === "string" && item.message.trim()
        ? item.message.trim()
        : JSON.stringify(item);
    return `${prefix}${message}`;
  }
  return String(item);
}

function clearImportFeedback() {
  const box = document.getElementById("import-feedback");
  const body = document.getElementById("import-feedback-body");
  box.classList.add("hidden");
  box.classList.remove("has-errors", "has-warnings");
  body.replaceChildren();
}

function renderImportFeedback(imported, skipped, errors, warnings) {
  const box = document.getElementById("import-feedback");
  const title = document.getElementById("import-feedback-title");
  const body = document.getElementById("import-feedback-body");

  body.replaceChildren();
  box.classList.remove("has-errors", "has-warnings");

  if (!errors.length && !warnings.length) {
    box.classList.add("hidden");
    return;
  }

  title.textContent = `CSV Import Feedback — ${imported} imported, ${skipped} skipped`;
  if (errors.length) {
    box.classList.add("has-errors");
  } else {
    box.classList.add("has-warnings");
  }

  const appendGroup = (label, items, toneClass, noun) => {
    if (!items.length) return;
    const section = document.createElement("div");

    const heading = document.createElement("div");
    heading.className = `feedback-group-title ${toneClass}`;
    heading.textContent = `${label} (${items.length})`;
    section.appendChild(heading);

    const list = document.createElement("ul");
    list.className = "feedback-list";
    for (const item of items.slice(0, MAX_FEEDBACK_ITEMS)) {
      const li = document.createElement("li");
      li.textContent = formatImportFeedbackItem(item);
      list.appendChild(li);
    }
    section.appendChild(list);

    const remaining = items.length - MAX_FEEDBACK_ITEMS;
    if (remaining > 0) {
      const more = document.createElement("div");
      more.className = "feedback-more";
      more.textContent = `...and ${remaining} more ${noun}${remaining === 1 ? "" : "s"}.`;
      section.appendChild(more);
    }

    body.appendChild(section);
  };

  appendGroup("Errors", errors, "is-error", "error");
  appendGroup("Warnings", warnings, "is-warning", "warning");
  box.classList.remove("hidden");
}

async function loadAll() {
  const [meta, deals, summary, followUps] = await Promise.all([
    api("/api/meta"),
    api("/api/deals"),
    api("/api/pipeline/summary"),
    api("/api/follow-ups"),
  ]);
  state.stages = meta.stages;
  state.services = meta.services;
  state.deals = deals;
  state.summary = summary;
  state.followUps = Array.isArray(followUps) ? followUps : [];
  renderAll();
}

function renderAll() {
  renderKPIs();
  renderBoard();
  renderFollowUps();
  renderSourceAnalytics();
  populateServiceOptions();
}

function renderKPIs() {
  const s = state.summary;
  document.getElementById("kpi-weighted").textContent = fmtINR(s.weighted_pipeline_value);
  document.getElementById("kpi-won").textContent = fmtINR(s.closed_won_revenue);
  document.getElementById("kpi-open").textContent = fmtINR(s.open_pipeline_value);
  document.getElementById("kpi-count").textContent = s.total_deals;
}

function renderBoard() {
  const board = document.getElementById("kanban-board");
  board.replaceChildren();

  const stageStats = Object.fromEntries(
    state.summary.by_stage.map((item) => [item.stage, item])
  );

  for (const stage of state.stages) {
    const col = document.createElement("div");
    col.className = "kanban-col";

    const info = stageStats[stage] || { probability: 0, count: 0, weighted_value: 0 };
    const header = document.createElement("div");
    header.className = "col-header";

    const stageLabel = document.createElement("span");
    stageLabel.textContent = `${stage} (${Math.round(info.probability * 100)}%)`;

    const metaLabel = document.createElement("span");
    metaLabel.className = "col-meta";
    metaLabel.textContent = `${info.count} · ${fmtINR(info.weighted_value)}`;

    header.appendChild(stageLabel);
    header.appendChild(metaLabel);
    col.appendChild(header);

    const stageDeals = state.deals.filter((d) => d.stage === stage);
    for (const deal of stageDeals) {
      const card = document.createElement("div");
      card.className = "deal-card";
      const scoreClass = deal.lead_score >= 70 ? "score-pill score-hot" : "score-pill";

      const companyEl = document.createElement("div");
      companyEl.className = "deal-company";
      companyEl.textContent = deal.company;

      const contactEl = document.createElement("div");
      contactEl.className = "deal-contact";
      contactEl.textContent = `${deal.name} · ${deal.service_name}`;

      const footerEl = document.createElement("div");
      footerEl.className = "deal-footer";

      const valueEl = document.createElement("strong");
      valueEl.textContent = fmtINR(deal.deal_value);

      const scoreEl = document.createElement("span");
      scoreEl.className = scoreClass;
      scoreEl.textContent = `Score ${deal.lead_score}`;

      footerEl.appendChild(valueEl);
      footerEl.appendChild(scoreEl);

      card.appendChild(companyEl);
      card.appendChild(contactEl);
      card.appendChild(footerEl);

      const select = document.createElement("select");
      select.className = "stage-select";
      for (const st of state.stages) {
        const opt = document.createElement("option");
        opt.value = st;
        opt.textContent = st;
        if (st === deal.stage) opt.selected = true;
        select.appendChild(opt);
      }
      select.addEventListener("click", (e) => e.stopPropagation());
      select.addEventListener("change", async (e) => {
        await moveDealStage(deal.id, e.target.value);
      });

      card.appendChild(select);
      card.addEventListener("click", () => openDrawer(deal.id));
      col.appendChild(card);
    }

    board.appendChild(col);
  }
}

function renderFollowUps() {
  const list = document.getElementById("followups-list");
  list.replaceChildren();

  const due = state.followUps;
  if (!due.length) {
    const empty = document.createElement("p");
    empty.className = "muted";
    empty.textContent = "No scheduled follow-ups.";
    list.appendChild(empty);
    return;
  }

  const dealValuesById = new Map(state.deals.map((d) => [d.id, d.deal_value]));

  for (const d of due.slice(0, 6)) {
    const item = document.createElement("div");
    item.className = "followup-item";

    const infoWrap = document.createElement("div");
    const companyEl = document.createElement("strong");
    companyEl.textContent = d.company;
    infoWrap.appendChild(companyEl);
    infoWrap.appendChild(document.createTextNode(` (${d.name})`));

    const metaEl = document.createElement("div");
    metaEl.className = "muted";
    const dealValue = dealValuesById.get(d.deal_id);
    metaEl.textContent = dealValue !== undefined
      ? `${d.stage} · ${fmtINR(dealValue)}`
      : d.stage;
    infoWrap.appendChild(metaEl);

    const statusEl = document.createElement("span");
    if (d.status === "overdue") {
      statusEl.className = "overdue";
      const overdueSuffix = d.days_overdue > 0 ? ` (${d.days_overdue}d)` : "";
      statusEl.textContent = `Overdue${overdueSuffix}: ${d.follow_up_date}`;
    } else if (d.status === "due_today") {
      statusEl.className = "due-today";
      statusEl.textContent = `Due today: ${d.follow_up_date}`;
    } else {
      statusEl.className = "muted";
      statusEl.textContent = `Due: ${d.follow_up_date}`;
    }

    item.appendChild(infoWrap);
    item.appendChild(statusEl);
    item.addEventListener("click", () => openDrawer(d.deal_id));
    list.appendChild(item);
  }
}

function renderSourceAnalytics() {
  const tbody = document.getElementById("source-tbody");
  const rows = state.summary?.by_source || [];
  tbody.innerHTML = "";

  if (!rows.length) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 5;
    td.className = "muted";
    td.textContent = "No source analytics yet. Add or import deals to view conversion rates.";
    tr.appendChild(td);
    tbody.appendChild(tr);
    return;
  }

  for (const s of rows) {
    const tr = document.createElement("tr");
    const cells = [
      s.source,
      String(s.total_deals),
      String(s.won_deals),
      `${s.conversion_rate}%`,
      fmtINR(s.won_revenue),
    ];
    for (const value of cells) {
      const td = document.createElement("td");
      td.textContent = value;
      tr.appendChild(td);
    }
    tbody.appendChild(tr);
  }
}

function populateServiceOptions() {
  const select = document.getElementById("new-deal-service");
  if (select.options.length > 0) return;
  for (const svc of state.services) {
    const opt = document.createElement("option");
    opt.value = svc.name;
    opt.textContent = `${svc.name} (~${fmtINR(svc.default_inr)})`;
    opt.dataset.defaultInr = svc.default_inr;
    select.appendChild(opt);
  }
  document.getElementById("new-deal-value").value = state.services[0]?.default_inr || 75000;
  select.addEventListener("change", () => {
    const chosen = select.options[select.selectedIndex];
    if (chosen?.dataset.defaultInr) {
      document.getElementById("new-deal-value").value = chosen.dataset.defaultInr;
    }
  });
}

async function moveDealStage(dealId, newStage) {
  await api(`/api/deals/${dealId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ stage: newStage }),
  });
  setStatus(`Moved deal to ${newStage}`);
  await loadAll();
  if (state.activeDealId === dealId) openDrawer(dealId);
}

function openDrawer(dealId) {
  const deal = state.deals.find((d) => d.id === dealId);
  if (!deal) return;
  state.activeDealId = dealId;

  document.getElementById("drawer-lead-id").textContent = deal.lead_id;
  document.getElementById("drawer-title").textContent = deal.company;
  document.getElementById("drawer-contact").textContent = `${deal.name} (${deal.email || "no email"})`;
  document.getElementById("drawer-service").textContent = deal.service_name;
  document.getElementById("drawer-source").textContent = deal.source;
  document.getElementById("drawer-value").textContent = fmtINR(deal.deal_value);

  const b = deal.score_breakdown;
  document.getElementById("drawer-score").textContent =
    `${deal.lead_score}/100 (Size ${b.deal_size} + Recency ${b.recency} + Eng ${b.engagement})`;

  const stageSelect = document.getElementById("drawer-stage");
  stageSelect.innerHTML = "";
  for (const st of state.stages) {
    const opt = document.createElement("option");
    opt.value = st;
    opt.textContent = st;
    if (st === deal.stage) opt.selected = true;
    stageSelect.appendChild(opt);
  }

  document.getElementById("drawer-followup").value = deal.follow_up_date || "";
  document.getElementById("draft-subject").value = "";
  document.getElementById("draft-body").value = "";

  const timeline = document.getElementById("activity-list");
  timeline.replaceChildren();
  for (const act of deal.activities) {
    const li = document.createElement("li");

    const typeEl = document.createElement("strong");
    typeEl.textContent = `[${String(act.activity_type || "note").toUpperCase()}]`;
    li.appendChild(typeEl);
    li.appendChild(document.createTextNode(` ${act.note || ""}`));

    const timeEl = document.createElement("small");
    timeEl.textContent = act.created_at || "";
    li.appendChild(timeEl);

    timeline.appendChild(li);
  }

  const drawer = document.getElementById("deal-drawer");
  drawer.classList.remove("hidden");
  drawer.setAttribute("aria-hidden", "false");
}

function closeDrawer() {
  state.activeDealId = null;
  const drawer = document.getElementById("deal-drawer");
  drawer.classList.add("hidden");
  drawer.setAttribute("aria-hidden", "true");
}

document.getElementById("btn-close-drawer").addEventListener("click", closeDrawer);

document.getElementById("btn-save-deal").addEventListener("click", async () => {
  if (!state.activeDealId) return;
  const stage = document.getElementById("drawer-stage").value;
  const follow_up_date = document.getElementById("drawer-followup").value;
  await api(`/api/deals/${state.activeDealId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ stage, follow_up_date }),
  });
  setStatus("Deal updated");
  await loadAll();
  openDrawer(state.activeDealId);
});

document.getElementById("btn-gen-draft").addEventListener("click", async () => {
  if (!state.activeDealId) return;
  const template_type = document.getElementById("draft-template").value;
  const draft = await api(`/api/deals/${state.activeDealId}/draft-followup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ template_type }),
  });
  document.getElementById("draft-subject").value = draft.subject;
  document.getElementById("draft-body").value = draft.body;
});

document.getElementById("activity-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  if (!state.activeDealId) return;
  const activity_type = document.getElementById("activity-type").value;
  const noteInput = document.getElementById("activity-note");
  const note = noteInput.value.trim();
  if (!note) return;

  await api(`/api/deals/${state.activeDealId}/activities`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ activity_type, note }),
  });
  noteInput.value = "";
  setStatus("Activity logged");
  await loadAll();
  openDrawer(state.activeDealId);
});

document.getElementById("btn-close-import-feedback").addEventListener("click", clearImportFeedback);

let isImportingCsv = false;

document.getElementById("csv-upload").addEventListener("change", async (e) => {
  const input = e.target;
  const label = document.getElementById("csv-upload-label");
  const file = input.files?.[0];
  if (!file || isImportingCsv) return;

  if (file.size === 0) {
    input.value = "";
    clearImportFeedback();
    setStatus("Import failed: Selected CSV file is empty.", "error", { persist: true });
    return;
  }

  isImportingCsv = true;
  input.disabled = true;
  label.classList.add("is-disabled");
  label.setAttribute("aria-disabled", "true");
  clearImportFeedback();
  setStatus("Importing CSV...", "info", { persist: true });

  let importSucceeded = false;
  let summaryMsg = "";
  let summaryTone = "success";

  try {
    const form = new FormData();
    form.append("file", file);
    const res = await api("/api/leads/import", { method: "POST", body: form });

    const imported = Number(res?.imported ?? 0);
    const skipped = Number(res?.skipped ?? 0);
    const errors = Array.isArray(res?.errors) ? res.errors : [];
    const warnings = Array.isArray(res?.warnings) ? res.warnings : [];

    const parts = [`Imported ${imported} leads (${skipped} skipped)`];
    if (errors.length) parts.push(`${errors.length} error${errors.length === 1 ? "" : "s"}`);
    if (warnings.length) parts.push(`${warnings.length} warning${warnings.length === 1 ? "" : "s"}`);
    summaryMsg = parts.join(" · ");

    if (errors.length) {
      summaryTone = imported > 0 ? "warning" : "error";
    } else if (warnings.length) {
      summaryTone = "warning";
    } else {
      summaryTone = "success";
    }

    importSucceeded = true;
    renderImportFeedback(imported, skipped, errors, warnings);
    setStatus(summaryMsg, summaryTone, { persist: summaryTone !== "success" });
  } catch (err) {
    const message = err?.message || "Unexpected error while importing CSV.";
    setStatus(`Import failed: ${message}`, "error", { persist: true });
  } finally {
    input.value = "";
    input.disabled = false;
    label.classList.remove("is-disabled");
    label.removeAttribute("aria-disabled");
    isImportingCsv = false;
  }

  if (importSucceeded) {
    try {
      await loadAll();
    } catch (refreshErr) {
      const refreshMessage = refreshErr?.message || "Could not refresh pipeline.";
      setStatus(`${summaryMsg} — Refresh failed: ${refreshMessage}`, "error", { persist: true });
    }
  }
});

const modal = document.getElementById("new-deal-modal");
document.getElementById("btn-new-deal").addEventListener("click", () => modal.classList.remove("hidden"));
document.getElementById("btn-close-modal").addEventListener("click", () => modal.classList.add("hidden"));

document.getElementById("new-deal-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const data = Object.fromEntries(new FormData(e.target).entries());
  data.deal_value = Number(data.deal_value);
  await api("/api/deals", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  e.target.reset();
  modal.classList.add("hidden");
  setStatus("New deal created");
  await loadAll();
});

document.getElementById("btn-sync-1a").addEventListener("click", async () => {
  const res = await api("/api/sync-quotes", { method: "POST" });
  setStatus(`Synced ${res.synced} new quotes from Project 1A`);
  await loadAll();
});

loadAll().catch((err) => {
  const message = err?.message || "Failed to load CRM data.";
  setStatus(`Load failed: ${message}`, "error", { persist: true });
});
