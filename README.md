# Qwerty Nova — SMB CRM, Lead Pipeline & Follow-Up Automator
**Team Alpha · Winter Internship Program 2026 · Week 2 (Project 2A)**

A Qwerty Nova-branded sales CRM for small businesses that turns scattered leads into a guided pipeline with weighted revenue forecasting, rule-based lead scoring (0–100), activity timelines, follow-up draft automation, CSV import/export, and source conversion analytics.

Seeded with **Project 1A's Kaevron Technologies pricing card** and compatible with **Project 1A's Supabase Postgres database** via `.env`.

## Team Ownership & Docs
- **Pushkar Shelar** — Tech Lead + Backend (Data, Logic & Deploy)
- **Pooja** — Frontend Dev (Kanban & Deal Drawer) $\rightarrow$ see [docs/MEMBER_2_FRONTEND_GUIDE.md](docs/MEMBER_2_FRONTEND_GUIDE.md)
- **Anuj** — Full-Stack + AI (Follow-Ups & QA) $\rightarrow$ see [docs/MEMBER_3_FULLSTACK_AI_GUIDE.md](docs/MEMBER_3_FULLSTACK_AI_GUIDE.md)

## 1. Setup & Run Locally (Windows PowerShell)

```powershell
py -3.13 -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

Open **http://127.0.0.1:8000** (interactive API docs: **http://127.0.0.1:8000/docs**, Markdown API reference: [docs/API.md](docs/API.md)).

## 2. Environment Configuration & Supabase (Project 1A Sync)
Copy `.env.example` to `.env` and configure any optional variables:
```env
DATABASE_URL=postgresql://postgres.<project-ref>:<password>@aws-0-<region>.pooler.supabase.com:6543/postgres
QN_SEED_DEMO=1
GEMINI_API_KEY=
CRM_DB_PATH=
```
- **`DATABASE_URL`:** When set, the CRM stores deals and activities in Supabase Postgres and automatically syncs new quotes from Project 1A (`quote_requests` table if present, otherwise `quotes`). Without `DATABASE_URL`, it runs locally on SQLite (`data/crm.sqlite3`).
- **`QN_SEED_DEMO`:** Set to `1` to seed sample CRM deals on first run when `crm_deals` is empty (`0` to disable).
- **`GEMINI_API_KEY`:** Optional server-side key for AI-personalized follow-up drafts on `POST /api/deals/{deal_id}/draft-followup` (sent via the `x-goog-api-key` header). When blank or unavailable, the endpoint automatically falls back to deterministic templates.
- **`CRM_DB_PATH`:** Optional override path for the local SQLite database file (defaults to `data/crm.sqlite3`).

## 3. Sample CSV Files
- **`data/sample_leads.csv`** — 12 realistic Indian SMB lead records using the original 8-column header (`name,company,email,phone,source,deal value,stage,last contact date`).
- **`data/sample_leads_full.csv`** — the same 12 records with `service_name` and `follow_up_date` appended to match the 10-column export format and exercise service alignment and follow-up reminders.

## 4. Run Tests

```powershell
venv\Scripts\python.exe -m unittest discover -s tests -v
```

## 5. Friday Demo Flow
`Import leads (data/sample_leads.csv or data/sample_leads_full.csv)` $\rightarrow$ `Move a deal to Closed-Won` $\rightarrow$ `View updated weighted pipeline revenue`
