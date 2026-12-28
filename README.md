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

Open **http://127.0.0.1:8000** (API docs: **http://127.0.0.1:8000/docs**).

## 2. Connect Supabase (Project 1A Database Sync)
Copy `.env.example` to `.env` and add your Supabase `DATABASE_URL`:
```env
DATABASE_URL=postgresql://postgres.<project-ref>:<password>@aws-0-<region>.pooler.supabase.com:6543/postgres
QN_SEED_DEMO=1
```
When `DATABASE_URL` is set, the CRM stores deals/activities in Supabase Postgres and automatically syncs quotes from Project 1A's `quotes` table. Without `DATABASE_URL`, it runs locally on SQLite (`data/crm.sqlite3`).

## 3. Run Tests

```powershell
venv\Scripts\python.exe -m unittest discover -s tests -v
```

## 4. Friday Demo Flow
`Import leads (data/sample_leads.csv)` $\rightarrow$ `Move a deal to Closed-Won` $\rightarrow$ `View updated weighted pipeline revenue`
