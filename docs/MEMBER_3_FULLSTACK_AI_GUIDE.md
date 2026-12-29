# Member 3 Guide — Full-Stack + AI (Follow-Ups, Analytics & QA)

**Owner:** Anuj  
**Project:** Qwerty Nova — Project 2A: SMB CRM, Lead Pipeline & Follow-Up Automator (Week 2)  
**Tech Lead / Backend:** Pushkar Shelar · **Frontend Dev:** Pooja · **Coordinator:** Tanishka · **API Reference:** [docs/API.md](API.md)

---

## 1. Your Core Deliverables (from Project Brief)
You own Follow-Up Automation, AI-assisted drafts, Source Conversion Analytics, Seed/Demo Data, and End-to-End QA:
1. **Follow-Up Automator & Task Reminders:**
   - Endpoint: `GET /api/follow-ups` — returns open deals with valid `follow_up_date` values classified as `overdue`, `due_today`, or `upcoming` (excluding `Closed-Won` / `Closed-Lost`) with `days_overdue`.
   - Surface due-today and overdue `follow_up_date` deals in the **Due & Overdue Follow-Ups** panel.
   - Maintain and enhance email/message draft templates (`auto`, `intro`, `proposal_followup`, `closing`, `checkin`).
2. **Practical AI-Assisted Drafts (Keep AI Practical):**
   - Per the brief: *lightweight follow-up draft prompts suitable for a one-week build, scaffolded in Antigravity*.
   - Endpoint: `POST /api/deals/{deal_id}/draft-followup` calling `generate_ai_followup_draft()` in `backend/logic.py` (uses Gemini when `GEMINI_API_KEY` is configured and falls back to `generate_followup_draft()`).
   - Keep the deterministic template fallback working 100% offline/without keys so the Friday demo never fails.
3. **Source Conversion Analytics View:**
   - Use `by_source` from `GET /api/pipeline/summary` (`total_deals`, `won_deals`, `lost_deals`, `open_deals`, `conversion_rate`, `won_revenue`).
   - Verify conversion rate math: $\text{won\_deals} / \text{total\_deals} \times 100$ (rounded to 1 decimal place).
4. **Realistic Business Data (from Project 1A) & CSV Import/Export:**
   - Seed services and deal values from Project 1A's **Kaevron Technologies pricing card** (`Business website`, `AI chatbot`, `Workflow automation`, `UI/UX design and branding`, `Web application or custom portal`, `Voice AI agent`).
   - Maintain `data/sample_leads.csv` with the 8 PDF CSV columns:
     `name, company, email, phone, source, deal value, stage, last contact date`
   - Maintain `data/sample_leads_full.csv` with the same records plus `service_name` and `follow_up_date`.
   - `GET /api/leads/export` exports all 10 columns in order (`name, company, email, phone, source, deal value, stage, last contact date, service_name, follow_up_date`).
   - `POST /api/leads/import` handles UTF-8 BOM, header normalization/aliases, validation, deduplication, and returns `{imported, skipped, errors, warnings}`. See [docs/API.md](API.md) for full rules.
5. **End-to-End QA, README & Friday Demo:**
   - Own `tests/test_api.py`, `README.md`, and the Friday demo walkthrough script.

---

## 2. Locked Schema & Scoring Rules (Align with Pushkar)
- **Deal Fields (API response):** `id`, `lead_id`, `source_quote_id`, `name`, `company`, `email`, `phone`, `source`, `service_name`, `deal_value`, `stage`, `lead_score`, `score_breakdown`, `last_contact_date`, `follow_up_date`, `activities`, `latest_note`, `created_at`, `updated_at`.
- **Lead Score (0–100):**
  - Deal Size: **0–40** pts (`round(min(40, max(0, (deal_value / 200000) * 40)))`)
  - Recency (`last_contact_date`): **0–30** pts (`<= 2` days: 30; `3–14` days: `max(5, 30 - (days_ago - 2) * 2)`; `> 14` days: 0; missing/invalid date: 10)
  - Engagement (logged activity count): **0–30** pts (`min(30, activity_count * 8)`)
  - `Closed-Lost` deals always score **0**.
- **Stage Win Probabilities:**
  - `New`: 10% | `Contacted`: 25% | `Proposal Sent`: 50% | `Negotiation`: 75% | `Closed-Won`: 100% | `Closed-Lost`: 0%

---

## 3. Friday Demo Criteria — End-to-End QA Checklist
Before the demo (confirm with **Tanishka** if Friday Jan 1, 2027 or earlier), verify this exact flow works end-to-end:
1. Click **Import CSV** and upload `data/sample_leads.csv`.
2. Confirm new leads appear in their Kanban columns and **Weighted Pipeline** increases.
3. Move a deal to **`Closed-Won`**.
4. Confirm **Weighted Pipeline** decreases by that deal's weighted amount and **Closed-Won Revenue** increases by the full deal value.
5. Open a deal drawer, log a call/email note (confirming `lead_score` updates), and click **Generate Draft** to verify personalized follow-up text.

---

## 4. Running Tests & Git Workflow
```powershell
git checkout -b feat/ai-followups-qa
venv\Scripts\python.exe -m unittest discover -s tests -v
```
Push your branch and open a PR to `main` for **Pushkar** to review.
