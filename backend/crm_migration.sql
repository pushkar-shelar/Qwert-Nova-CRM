-- Qwerty Nova SMB CRM (Project 2A) — Supabase PostgreSQL Schema Migration
-- Safe to re-run (idempotent).

BEGIN;

CREATE TABLE IF NOT EXISTS public.crm_deals (
    id SERIAL PRIMARY KEY,
    lead_id TEXT NOT NULL UNIQUE,
    source_quote_id INTEGER UNIQUE,
    name TEXT NOT NULL,
    company TEXT NOT NULL,
    email TEXT NOT NULL DEFAULT '',
    phone TEXT NOT NULL DEFAULT '',
    source TEXT NOT NULL DEFAULT 'Website',
    service_name TEXT NOT NULL DEFAULT 'Business website',
    deal_value DOUBLE PRECISION NOT NULL DEFAULT 0,
    stage TEXT NOT NULL DEFAULT 'New',
    loss_reason TEXT NOT NULL DEFAULT '',
    last_contact_date TEXT NOT NULL DEFAULT '',
    follow_up_date TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

ALTER TABLE public.crm_deals
    ADD COLUMN IF NOT EXISTS loss_reason TEXT NOT NULL DEFAULT '';

CREATE TABLE IF NOT EXISTS public.crm_activities (
    id SERIAL PRIMARY KEY,
    deal_id INTEGER NOT NULL REFERENCES public.crm_deals(id) ON DELETE CASCADE,
    activity_type TEXT NOT NULL DEFAULT 'note',
    note TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_crm_deals_stage ON public.crm_deals(stage);
CREATE INDEX IF NOT EXISTS idx_crm_activities_deal_id ON public.crm_activities(deal_id, id DESC);

COMMIT;
