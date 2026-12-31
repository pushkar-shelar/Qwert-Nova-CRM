# Member 2 Guide — Frontend Dev (CRM UI: Kanban & Deal Drawer)

**Owner:** Pooja  
**Project:** Qwerty Nova — Project 2A: SMB CRM, Lead Pipeline & Follow-Up Automator (Week 2)  
**Tech Lead / Backend:** Pushkar Shelar · **Full-Stack + AI:** Anuj · **Coordinator:** Tanishka · **API Reference:** [docs/API.md](API.md)

---

## 1. Your Core Deliverables (from Project Brief)
You own the visual CRM interface in `frontend/` (`index.html`, `styles.css`, `app.js`):
1. **Visual Deal Pipeline (Kanban Board):**
   - 6 columns matching the locked stages and win probabilities:
     - `New` (10%)
     - `Contacted` (25%)
     - `Proposal Sent` (50%)
     - `Negotiation` (75%)
     - `Closed-Won` (100%)
     - `Closed-Lost` (0%)
   - Show per-stage deal count and weighted value in each column header.
   - Support moving deals between stages (drag-and-drop and/or stage selector) and immediately refresh the KPI forecast bar.
2. **KPI Forecast Header:**
   - **Weighted Pipeline** = $\sum (\text{open deal value} \times \text{stage probability})$.
   - **Closed-Won Revenue** shown **separately** from open weighted pipeline.
   - Open Pipeline (raw) and Total Deals count.
3. **Deal Drawer & Activity Timeline:**
   - Clicking any deal card opens the slide-over Deal Drawer.
   - Display contact details (`name`, `company`, `email`, `phone`), `source`, `service_name`, `deal_value`, and the **0–100 Lead Score** breakdown (`deal_size 40` + `recency 30` + `engagement 30`).
   - Allow updating `stage` and `follow_up_date`.
   - Include the **Activity Timeline** form (`call`, `email`, `note`) + chronological history list.
4. **Responsive Layout & Branding:**
   - Qwerty Nova-branded clean UI that works smoothly on desktop and mobile screens.
   - Include the **Import CSV**, **Export CSV**, and **+ New Deal** controls in the top bar.

---

## 2. Locked Deal Schema (Backend Contract)
Every deal returned by `GET /api/deals` has these exact fields:
```json
{
  "id": 1,
  "lead_id": "LD-1001",
  "name": "Aarav Mehta",
  "company": "Verve Retail",
  "email": "aarav@ververetail.example",
  "phone": "+91-98201-11001",
  "source": "Quote Portal",
  "service_name": "AI chatbot",
  "deal_value": 135000.0,
  "stage": "Proposal Sent",
  "lead_score": 65,
  "score_breakdown": { "total": 65, "deal_size": 27, "recency": 30, "engagement": 8 },
  "last_contact_date": "2026-12-27",
  "follow_up_date": "2026-12-30",
  "activities": [
    { "id": 1, "deal_id": 1, "activity_type": "note", "note": "Sent scope", "created_at": "2026-12-27T10:00:00+00:00" }
  ]
}
```

---

## 3. API Endpoints You Will Use
- `GET /api/meta` — returns `stages` and Kaevron Technologies `services` list.
- `GET /api/deals` — lists all deals with scores and activities.
- `POST /api/deals` — creates a new deal.
- `PATCH /api/deals/{id}` — updates `stage`, `follow_up_date`, or deal fields (auto-logs stage change).
- `POST /api/deals/{id}/activities` — logs `{ "activity_type": "call" | "email" | "note", "note": "..." }`.
- `GET /api/pipeline/summary` — returns `total_deals`, `open_pipeline_value`, `weighted_pipeline_value`, `closed_won_revenue`, `closed_lost_value`, `by_stage`, and `by_source`.
- `GET /api/follow-ups` — returns open deals with valid `follow_up_date` sorted by `overdue`, `due_today`, `upcoming`, with `deal_id`, `status`, and `days_overdue`.
- `POST /api/leads/import` — `multipart/form-data` CSV upload returning `{ imported, skipped, errors, warnings }`; `errors` and `warnings` contain `{ row, field, message }` items (validation failures vs. skipped duplicates/non-blocking notices).
- `GET /api/leads/export` — downloads 10-column CSV (`qwerty_nova_leads.csv`, including `service_name` and `follow_up_date`).

See [docs/API.md](API.md) for complete request/response schemas and error details.

---

## 4. Friday Demo Criteria (Your UI Must Support This Smoothly)
> **Import leads (CSV) $\rightarrow$ Move a deal to `Closed-Won` $\rightarrow$ View the updated weighted pipeline revenue (and separate Closed-Won revenue).**

---

## 5. Local Setup & Git Workflow
```powershell
git checkout -b ui/kanban-drawer
venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```
Open **http://127.0.0.1:8000**. When your UI changes are ready, push your branch and open a PR to `main` for **Pushkar** to review.
