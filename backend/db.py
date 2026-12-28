"""Database layer supporting both local SQLite and Supabase Postgres (via DATABASE_URL)."""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from .logic import QUOTE_STATUS_TO_STAGE, compute_lead_score

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = ROOT_DIR / "data" / "crm.sqlite3"


def load_env() -> None:
    env_path = ROOT_DIR / ".env"
    if not env_path.is_file():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and val and key not in os.environ:
            os.environ[key] = val


load_env()


def database_url() -> str | None:
    return os.getenv("DATABASE_URL", "").strip() or None


def get_db_path() -> Path:
    env_path = os.environ.get("CRM_DB_PATH")
    return Path(env_path) if env_path else DEFAULT_DB_PATH


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def get_sqlite_conn() -> Iterator[sqlite3.Connection]:
    db_path = get_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def get_pg_conn(url: str):
    import psycopg
    from psycopg.rows import dict_row

    with psycopg.connect(url, row_factory=dict_row) as conn:
        yield conn


def init_db() -> None:
    """Initialize tables in Supabase Postgres (if DATABASE_URL is set) or local SQLite."""
    url = database_url()
    if url:
        with get_pg_conn(url) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS crm_deals (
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
                    last_contact_date TEXT NOT NULL DEFAULT '',
                    follow_up_date TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS crm_activities (
                    id SERIAL PRIMARY KEY,
                    deal_id INTEGER NOT NULL REFERENCES crm_deals(id) ON DELETE CASCADE,
                    activity_type TEXT NOT NULL DEFAULT 'note',
                    note TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            sync_1a_quotes_pg(conn)
            count = conn.execute("SELECT COUNT(*) AS cnt FROM crm_deals").fetchone()["cnt"]
            if count == 0 and os.getenv("QN_SEED_DEMO", "1") == "1":
                _seed_initial_deals(conn, is_pg=True)
        return

    with get_sqlite_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS crm_deals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                lead_id TEXT NOT NULL UNIQUE,
                source_quote_id INTEGER UNIQUE,
                name TEXT NOT NULL,
                company TEXT NOT NULL,
                email TEXT NOT NULL DEFAULT '',
                phone TEXT NOT NULL DEFAULT '',
                source TEXT NOT NULL DEFAULT 'Website',
                service_name TEXT NOT NULL DEFAULT 'Business website',
                deal_value REAL NOT NULL DEFAULT 0,
                stage TEXT NOT NULL DEFAULT 'New',
                last_contact_date TEXT NOT NULL DEFAULT '',
                follow_up_date TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS crm_activities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                deal_id INTEGER NOT NULL,
                activity_type TEXT NOT NULL DEFAULT 'note',
                note TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (deal_id) REFERENCES crm_deals(id) ON DELETE CASCADE
            );
            """
        )
        count = conn.execute("SELECT COUNT(*) FROM crm_deals").fetchone()[0]
        if count == 0 and os.getenv("QN_SEED_DEMO", "1") == "1":
            _seed_initial_deals(conn, is_pg=False)


def _ph(is_pg: bool) -> str:
    return "%s" if is_pg else "?"


def _seed_initial_deals(conn: Any, is_pg: bool) -> None:
    today = date.today()
    d = lambda offset: (today + timedelta(days=offset)).isoformat()
    ts = now_iso()
    p = _ph(is_pg)

    seed_deals = [
        ("LD-1001", "Aarav Mehta", "Verve Retail", "aarav@ververetail.example", "+91-98201-11001", "Quote Portal", "AI chatbot", 135000, "Proposal Sent", d(-1), d(2), "Sent WhatsApp + OpenAI chatbot scope"),
        ("LD-1002", "Priya Nair", "Kinetix Logistics", "priya@kinetix.example", "+91-98201-11002", "LinkedIn", "Workflow automation", 105000, "Negotiation", d(0), d(1), "Reviewing n8n ERP sync milestones"),
        ("LD-1003", "Rohan Kulkarni", "Aether Clinics", "rohan@aether.example", "+91-98201-11003", "Referral", "Business website", 75000, "Closed-Won", d(-3), "", "Signed 40/40/20 contract"),
        ("LD-1004", "Sneha Iyer", "NovaFin Advisory", "sneha@novafin.example", "+91-98201-11004", "Website", "Web application or custom portal", 250000, "Contacted", d(-2), d(0), "Discovery call completed; due today"),
        ("LD-1005", "Vikram Desai", "Bloom Studio", "vikram@bloom.example", "+91-98201-11005", "Cold Outreach", "UI/UX design and branding", 70000, "New", d(-6), d(-1), "Initial outreach sent; overdue follow-up"),
        ("LD-1006", "Meera Joshi", "CloudCart India", "meera@cloudcart.example", "+91-98201-11006", "Quote Portal", "Voice AI agent", 180000, "Negotiation", d(-1), d(1), "Demoed order-status voice bot"),
        ("LD-1007", "Karan Kapoor", "Zenith Foods", "karan@zenith.example", "+91-98201-11007", "Referral", "AI chatbot", 150000, "Closed-Won", d(-5), "", "Kickoff scheduled next Monday"),
        ("LD-1008", "Ananya Rao", "PixelCraft Media", "ananya@pixelcraft.example", "+91-98201-11008", "Cold Outreach", "Business website", 65000, "Closed-Lost", d(-12), "", "Chose in-house freelancer due to budget"),
    ]

    for row in seed_deals:
        lead_id, name, company, email, phone, source, service_name, deal_value, stage, last_contact, follow_up, note = row
        sql = (
            f"INSERT INTO crm_deals (lead_id, source_quote_id, name, company, email, phone, source, "
            f"service_name, deal_value, stage, last_contact_date, follow_up_date, created_at, updated_at) "
            f"VALUES ({p}, NULL, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})"
        )
        if is_pg:
            deal_id = conn.execute(sql + " RETURNING id", (
                lead_id, name, company, email, phone, source, service_name,
                deal_value, stage, last_contact, follow_up, ts, ts,
            )).fetchone()["id"]
        else:
            deal_id = conn.execute(sql, (
                lead_id, name, company, email, phone, source, service_name,
                deal_value, stage, last_contact, follow_up, ts, ts,
            )).lastrowid

        if note:
            conn.execute(
                f"INSERT INTO crm_activities (deal_id, activity_type, note, created_at) VALUES ({p}, {p}, {p}, {p})",
                (deal_id, "note", note, ts),
            )


def sync_1a_quotes_pg(conn: Any) -> int:
    """Sync Project 1A quotes from Supabase (`quote_requests` or `quotes`) into `crm_deals`."""
    has_quote_requests = conn.execute(
        "SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'quote_requests'"
    ).fetchone()
    has_quotes = conn.execute(
        "SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'quotes'"
    ).fetchone()

    if has_quote_requests:
        rows = conn.execute(
            """
            SELECT q.quote_number AS qid, q.status, q.created_at, q.updated_at, q.payload
            FROM quote_requests q
            LEFT JOIN crm_deals d ON d.source_quote_id = q.quote_number
            WHERE d.id IS NULL AND q.quote_number IS NOT NULL
            ORDER BY q.quote_number ASC
            """
        ).fetchall()
    elif has_quotes:
        rows = conn.execute(
            """
            SELECT q.id AS qid, q.status, q.created_at, q.updated_at, q.payload
            FROM quotes q
            LEFT JOIN crm_deals d ON d.source_quote_id = q.id
            WHERE d.id IS NULL
            ORDER BY q.id ASC
            """
        ).fetchall()
    else:
        return 0

    synced = 0
    for row in rows:
        qid = int(row["qid"])
        payload = row["payload"] if isinstance(row["payload"], dict) else json.loads(row["payload"] or "{}")
        contact = payload.get("contact") or {}
        est = payload.get("estimate") or {}
        if isinstance(est.get("amount"), (int, float)):
            deal_value = float(est["amount"])
        elif isinstance(est.get("min"), (int, float)) and isinstance(est.get("max"), (int, float)):
            deal_value = round((float(est["min"]) + float(est["max"])) / 2.0, 2)
        else:
            deal_value = 0.0

        max_id = conn.execute("SELECT COALESCE(MAX(id), 0) AS m FROM crm_deals").fetchone()["m"]
        lead_id = f"LD-{1001 + max_id}"
        stage = QUOTE_STATUS_TO_STAGE.get(row["status"], "New")
        created_at = str(row["created_at"] or now_iso())
        updated_at = str(row["updated_at"] or created_at)

        deal_id = conn.execute(
            """
            INSERT INTO crm_deals (
                lead_id, source_quote_id, name, company, email, phone, source,
                service_name, deal_value, stage, last_contact_date, follow_up_date,
                created_at, updated_at
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                lead_id,
                qid,
                contact.get("name") or "Quote Lead",
                contact.get("company") or "Unknown Company",
                contact.get("email") or "",
                contact.get("phone") or "",
                "Quote Portal",
                payload.get("serviceName") or "Business website",
                deal_value,
                stage,
                updated_at[:10],
                "",
                created_at,
                updated_at,
            ),
        ).fetchone()["id"]
        note = payload.get("notes") or f"Synced from Project 1A Quote QN-{qid}"
        conn.execute(
            "INSERT INTO crm_activities (deal_id, activity_type, note, created_at) VALUES (%s, %s, %s, %s)",
            (deal_id, "note", f"[QN-{qid}] {note}", created_at),
        )
        synced += 1
    return synced


@contextmanager
def db_session() -> Iterator[tuple[Any, bool]]:
    url = database_url()
    if url:
        with get_pg_conn(url) as conn:
            yield conn, True
    else:
        with get_sqlite_conn() as conn:
            yield conn, False


def next_lead_id(conn: Any, is_pg: bool) -> str:
    row = conn.execute("SELECT COALESCE(MAX(id), 0) AS m FROM crm_deals").fetchone()
    max_id = row["m"] if is_pg else row[0]
    return f"LD-{1001 + max_id}"


def enrich_deal(conn: Any, row: Any, is_pg: bool) -> dict[str, Any]:
    deal = dict(row)
    p = _ph(is_pg)
    activities = [
        dict(a)
        for a in conn.execute(
            f"SELECT id, deal_id, activity_type, note, created_at FROM crm_activities WHERE deal_id = {p} ORDER BY id DESC",
            (deal["id"],),
        ).fetchall()
    ]
    score = compute_lead_score(
        deal_value=float(deal["deal_value"]),
        last_contact_date=deal["last_contact_date"],
        activity_count=len(activities),
        stage=deal["stage"],
    )
    deal["lead_score"] = score["total"]
    deal["score_breakdown"] = score
    deal["activities"] = activities
    deal["latest_note"] = activities[0]["note"] if activities else ""
    return deal
