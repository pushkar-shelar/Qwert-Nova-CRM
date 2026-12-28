# Member 3 Guide — Full-Stack + AI (Follow-Ups, Analytics & QA)

**Owner:** Anuj  
**Project:** Qwerty Nova — Project 2A: SMB CRM, Lead Pipeline & Follow-Up Automator (Week 2)  
**Tech Lead / Backend:** Pushkar Shelar · **Frontend Dev:** Pooja · **Coordinator:** Tanishka

---

## 1. Your Core Deliverables (from Project Brief)
You own Follow-Up Automation, AI-assisted drafts, Source Conversion Analytics, Seed/Demo Data, and End-to-End QA:
1. **Follow-Up Automator & Task Reminders:**
   - Surface due-today and overdue `follow_up_date` deals (excluding `Closed-Won` / `Closed-Lost`) in the **Due & Overdue Follow-Ups** panel.
   - Maintain and enhance email/message draft templates (`auto`, `intro`, `proposal_followup`, `closing`, `checkin`).
2. **Practical AI-Assisted Drafts (Keep AI Practical):**
   - Per the brief: *lightweight follow-up draft prompts suitable for a one-week build, scaffolded in Antigravity*.
   - Endpoint: `POST /api/deals/{id}/draft-followup` in `backend/logic.py` (`generate_followup_draft`).
   - Keep the deterministic template fallback working 100% offline/without keys so the Friday demo never fails, and optionally enhance with a lightweight LLM prompt if an API key is configured.
3. **Source Conversion Analytics View:**
   - Use `by_source` from `GET /api/pipeline/summary` (`total_deals`, `won_deals`, `conversion_rate`, `won_revenue`).
   - Verify conversion rate math: $\text{won\_deals} / \text{total\_deals} \times 100$.
4. **Realistic Business Data (from Project 1A):**
   - Seed services and deal values from Project 1A's **Kaevron Technologies pricing card** (`Business website`, `AI chatbot`, `Workflow automation`, `UI/UX design and branding`, `Web application or custom portal`, `Voice AI agent`).
   - Maintain `data/sample_leads.csv` with the exact PDF CSV columns:
     `name, company, email, phone, source, deal value, stage, last contact date`
5. **End-to-End QA, README & Friday Demo:**
   - Own `tests/test_api.py`, `README.md`, and the Friday demo walkthrough script.

---

## 2. Locked Schema & Scoring Rules (Align with Pushkar)
- **Deal Fields:** `lead_id`, `name`, `company`, `email`, `phone`, `source`, `deal_value`, `stage`, `lead_score`, `last_contact_date`, `activity_notes`, `follow_up_date`, `created_at` / `updated_at`.
- **Lead Score (0–100):**
  - Deal Size: **0–40** pts
  - Recency (`last_contact_date`): **0–30** pts
  - Engagement (logged call/email/note count): **0–30** pts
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
