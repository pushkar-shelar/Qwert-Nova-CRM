"""Database layer supporting both local SQLite and Supabase Postgres (via DATABASE_URL)."""

from __future__ import annotations

import json
import os
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from .logic import QUOTE_STATUS_TO_STAGE, STAGE_TO_QUOTE_STATUS, compute_lead_score

_LAST_SYNC_TS: float = 0.0
_SYNC_TTL_SECONDS: float = 20.0

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = Path("/tmp/crm.sqlite3") if os.getenv("VERCEL") else ROOT_DIR / "data" / "crm.sqlite3"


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

    with psycopg.connect(url, connect_timeout=10, row_factory=dict_row) as conn:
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
            conn.execute("ALTER TABLE crm_deals ADD COLUMN IF NOT EXISTS loss_reason TEXT NOT NULL DEFAULT ''")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_crm_deals_stage ON crm_deals(stage)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_crm_activities_deal_id ON crm_activities(deal_id, id DESC)")
            sync_1a_quotes_pg(conn, force=True)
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
                loss_reason TEXT NOT NULL DEFAULT '',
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
        cols = {r[1] for r in conn.execute("PRAGMA table_info(crm_deals)").fetchall()}
        if "loss_reason" not in cols:
            conn.execute("ALTER TABLE crm_deals ADD COLUMN loss_reason TEXT NOT NULL DEFAULT ''")


def _ph(is_pg: bool) -> str:
    return "%s" if is_pg else "?"


def _extract_quote_deal_value(row: dict[str, Any], payload: dict[str, Any]) -> float:
    est = payload.get("estimate") or {}
    if isinstance(est.get("amount"), (int, float)):
        return float(est["amount"])
    low = est.get("low") if isinstance(est.get("low"), (int, float)) else est.get("min")
    high = est.get("high") if isinstance(est.get("high"), (int, float)) else est.get("max")
    if isinstance(low, (int, float)) and isinstance(high, (int, float)):
        return round((float(low) + float(high)) / 2.0, 2)
    est_min = row.get("estimated_min")
    est_max = row.get("estimated_max")
    if isinstance(est_min, (int, float)) and isinstance(est_max, (int, float)):
        return round((float(est_min) + float(est_max)) / 2.0, 2)
    if isinstance(est_min, (int, float)):
        return float(est_min)
    return 0.0


def sync_1a_quotes_pg(conn: Any, force: bool = False) -> int:
    """Sync Project 1A quotes from Supabase (`quote_requests` or `quotes`) into `crm_deals`."""
    global _LAST_SYNC_TS
    now_mono = time.monotonic()
    if not force and (now_mono - _LAST_SYNC_TS) < _SYNC_TTL_SECONDS:
        return 0
    _LAST_SYNC_TS = now_mono

    has_quote_requests = conn.execute(
        "SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'quote_requests'"
    ).fetchone()
    has_quotes = conn.execute(
        "SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'quotes'"
    ).fetchone()

    if has_quote_requests:
        # 1. Update already-synced deals when quote_requests has a newer updated_at
        synced_rows = conn.execute(
            """
            SELECT d.id AS deal_id, d.stage AS crm_stage, d.deal_value AS crm_value,
                   d.updated_at AS crm_updated_at,
                   q.status, q.updated_at AS q_updated_at, q.created_at AS q_created_at,
                   q.estimated_min, q.estimated_max, q.payload
            FROM crm_deals d
            JOIN quote_requests q ON q.quote_number = d.source_quote_id
            """
        ).fetchall()
        for sr in synced_rows:
            sp = sr["payload"] if isinstance(sr["payload"], dict) else json.loads(sr["payload"] or "{}")
            new_val = _extract_quote_deal_value(sr, sp)
            new_stage = QUOTE_STATUS_TO_STAGE.get(sr["status"], sr["crm_stage"])
            q_updated = str(sr["q_updated_at"] or sr["q_created_at"] or "")
            crm_updated = str(sr["crm_updated_at"] or "")

            needs_backfill = sr["crm_value"] == 0 and new_val > 0
            quote_is_newer = bool(q_updated and q_updated > crm_updated)
            if not (needs_backfill or (quote_is_newer and (new_stage != sr["crm_stage"] or new_val != sr["crm_value"]))):
                continue

            conn.execute(
                "UPDATE crm_deals SET stage = %s, deal_value = %s, last_contact_date = %s, updated_at = %s WHERE id = %s",
                (
                    new_stage if quote_is_newer else sr["crm_stage"],
                    new_val if new_val > 0 else sr["crm_value"],
                    q_updated[:10] if quote_is_newer and q_updated else str(sr["crm_updated_at"] or "")[:10],
                    q_updated if quote_is_newer else crm_updated,
                    sr["deal_id"],
                ),
            )
            if quote_is_newer and new_stage != sr["crm_stage"]:
                conn.execute(
                    "INSERT INTO crm_activities (deal_id, activity_type, note, created_at) VALUES (%s, %s, %s, %s)",
                    (sr["deal_id"], "note", f"Synced from Project 1A: {sr['crm_stage']} -> {new_stage}", q_updated or now_iso()),
                )

        rows = conn.execute(
            """
            SELECT q.quote_number AS qid, q.status, q.created_at, q.updated_at,
                   q.client_name, q.client_email, q.company_name,
                   q.estimated_min, q.estimated_max, q.payload
            FROM quote_requests q
            LEFT JOIN crm_deals d ON d.source_quote_id = q.quote_number
            WHERE d.id IS NULL AND q.quote_number IS NOT NULL
            ORDER BY q.quote_number ASC
            """
        ).fetchall()
    elif has_quotes:
        rows = conn.execute(
            """
            SELECT q.id AS qid, q.status, q.created_at, q.updated_at,
                   NULL AS client_name, NULL AS client_email, NULL AS company_name,
                   NULL AS estimated_min, NULL AS estimated_max, q.payload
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
        deal_value = _extract_quote_deal_value(row, payload)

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
                contact.get("name") or row.get("client_name") or "Quote Lead",
                contact.get("company") or row.get("company_name") or "Unknown Company",
                contact.get("email") or row.get("client_email") or "",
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


def push_stage_to_1a_quote(conn: Any, source_quote_id: int | None, new_stage: str) -> bool:
    """Two-way sync: propagate CRM stage changes back to Project 1A's `quote_requests` in Supabase."""
    if not source_quote_id:
        return False
    target_status = STAGE_TO_QUOTE_STATUS.get(new_stage)
    if not target_status:
        return False
    has_qr = conn.execute(
        "SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'quote_requests'"
    ).fetchone()
    if not has_qr:
        return False
    row = conn.execute(
        "SELECT payload FROM quote_requests WHERE quote_number = %s",
        (source_quote_id,),
    ).fetchone()
    if not row:
        return False
    ts = now_iso()
    payload = row["payload"] if isinstance(row["payload"], dict) else json.loads(row["payload"] or "{}")
    if isinstance(payload, dict):
        payload["status"] = target_status
        payload["updatedAt"] = ts
        conn.execute(
            "UPDATE quote_requests SET status = %s, updated_at = %s, payload = %s WHERE quote_number = %s",
            (target_status, ts, json.dumps(payload), source_quote_id),
        )
    else:
        conn.execute(
            "UPDATE quote_requests SET status = %s, updated_at = %s WHERE quote_number = %s",
            (target_status, ts, source_quote_id),
        )
    return True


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
    return enrich_deals_batch(conn, [row], is_pg)[0]


def enrich_deals_batch(conn: Any, rows: list[Any], is_pg: bool) -> list[dict[str, Any]]:
    """Attach activities and computed lead scores in a single batch query (avoids N+1)."""
    if not rows:
        return []

    deals = [dict(r) for r in rows]
    deal_ids = [d["id"] for d in deals]
    activities_by_deal: dict[int, list[dict[str, Any]]] = {did: [] for did in deal_ids}

    p = _ph(is_pg)
    placeholders = ", ".join(p for _ in deal_ids)
    act_rows = conn.execute(
        f"SELECT id, deal_id, activity_type, note, created_at FROM crm_activities "
        f"WHERE deal_id IN ({placeholders}) ORDER BY id DESC",
        deal_ids,
    ).fetchall()
    for a in act_rows:
        ad = dict(a)
        activities_by_deal.setdefault(ad["deal_id"], []).append(ad)

    for deal in deals:
        activities = activities_by_deal.get(deal["id"], [])
        score = compute_lead_score(
            deal_value=float(deal["deal_value"]),
            last_contact_date=deal["last_contact_date"],
            activity_count=len(activities),
            stage=deal["stage"],
            activities=activities,
        )
        deal["lead_score"] = score["total"]
        deal["score_breakdown"] = score
        deal["activities"] = activities
        deal["latest_note"] = activities[0]["note"] if activities else ""

    return deals
