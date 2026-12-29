const state = {
  stages: [],
  services: [],
  deals: [],
  summary: null,
  activeDealId: null,
};

const fmtINR = (n) => `₹${Number(n || 0).toLocaleString("en-IN")}`;

function setStatus(msg) {
  const el = document.getElementById("status-msg");
  el.textContent = msg;
  if (msg) setTimeout(() => { if (el.textContent === msg) el.textContent = ""; }, 3500);
}

async function api(path, options = {}) {
  const res = await fetch(path, options);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Request failed (${res.status})`);
  }
  return res.json();
}

async function loadAll() {
  const [meta, deals, summary] = await Promise.all([
    api("/api/meta"),
    api("/api/deals"),
    api("/api/pipeline/summary"),
  ]);
  state.stages = meta.stages;
  state.services = meta.services;
  state.deals = deals;
  state.summary = summary;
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
  board.innerHTML = "";

  const stageStats = Object.fromEntries(
    state.summary.by_stage.map((item) => [item.stage, item])
  );

  for (const stage of state.stages) {
    const col = document.createElement("div");
    col.className = "kanban-col";

    const info = stageStats[stage] || { probability: 0, count: 0, weighted_value: 0 };
    const header = document.createElement("div");
    header.className = "col-header";
    header.innerHTML = `
      <span>${stage} (${Math.round(info.probability * 100)}%)</span>
      <span class="col-meta">${info.count} · ${fmtINR(info.weighted_value)}</span>
    `;
    col.appendChild(header);

    const stageDeals = state.deals.filter((d) => d.stage === stage);
    for (const deal of stageDeals) {
      const card = document.createElement("div");
      card.className = "deal-card";
      const scoreClass = deal.lead_score >= 70 ? "score-pill score-hot" : "score-pill";

      card.innerHTML = `
        <div class="deal-company">${deal.company}</div>
        <div class="deal-contact">${deal.name} · ${deal.service_name}</div>
        <div class="deal-footer">
          <strong>${fmtINR(deal.deal_value)}</strong>
          <span class="${scoreClass}">Score ${deal.lead_score}</span>
        </div>
      `;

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
  const today = new Date().toISOString().slice(0, 10);
  const due = state.deals
    .filter((d) => d.follow_up_date && !["Closed-Won", "Closed-Lost"].includes(d.stage))
    .sort((a, b) => a.follow_up_date.localeCompare(b.follow_up_date));

  if (!due.length) {
    list.innerHTML = `<p class="muted">No scheduled follow-ups.</p>`;
    return;
  }

  list.innerHTML = "";
  for (const d of due.slice(0, 6)) {
    const isOverdue = d.follow_up_date < today;
    const item = document.createElement("div");
    item.className = "followup-item";
    item.innerHTML = `
      <div>
        <strong>${d.company}</strong> (${d.name})
        <div class="muted">${d.stage} · ${fmtINR(d.deal_value)}</div>
      </div>
      <span class="${isOverdue ? "overdue" : "muted"}">
        ${isOverdue ? "Overdue: " : "Due: "}${d.follow_up_date}
      </span>
    `;
    item.addEventListener("click", () => openDrawer(d.id));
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
  timeline.innerHTML = "";
  for (const act of deal.activities) {
    const li = document.createElement("li");
    li.innerHTML = `<strong>[${act.activity_type.toUpperCase()}]</strong> ${act.note}<small>${act.created_at}</small>`;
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

document.getElementById("csv-upload").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  if (!file) return;
  const form = new FormData();
  form.append("file", file);
  const res = await api("/api/leads/import", { method: "POST", body: form });
  e.target.value = "";
  setStatus(`Imported ${res.imported} leads (${res.skipped} skipped)`);
  await loadAll();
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

loadAll().catch((err) => alert(err.message));
