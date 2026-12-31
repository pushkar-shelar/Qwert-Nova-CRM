"""Standalone FastAPI app for Qwerty Nova SMB CRM (Project 2A)."""

from __future__ import annotations

import csv
import io
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .auth import (
    AdminLoginRequest,
    GoogleAuthRequest,
    admin_required,
    authenticate_admin_credentials,
    authenticate_admin_google,
    clear_admin_cookie,
    google_client_id,
    read_admin_session,
    session_response,
    set_admin_cookie,
)
from .db import database_url, db_session, enrich_deal, enrich_deals_batch, init_db, next_lead_id, now_iso, sync_1a_quotes_pg
from .logic import (
    KAEVRON_SERVICES,
    STAGES,
    classify_followup,
    compute_pipeline_summary,
    generate_ai_followup_draft,
)

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

StageLiteral = Literal[
    "New",
    "Contacted",
    "Proposal Sent",
    "Negotiation",
    "Closed-Won",
    "Closed-Lost",
]


class DealCreate(BaseModel):
    name: str = Field(..., min_length=1)
    company: str = Field(..., min_length=1)
    email: str = ""
    phone: str = ""
    source: str = "Website"
    service_name: str = "Business website"
    deal_value: float = Field(..., ge=0)
    stage: StageLiteral = "New"
    last_contact_date: str = ""
    follow_up_date: str = ""


class DealUpdate(BaseModel):
    name: str | None = None
    company: str | None = None
    email: str | None = None
    phone: str | None = None
    source: str | None = None
    service_name: str | None = None
    deal_value: float | None = Field(default=None, ge=0)
    stage: StageLiteral | None = None
    last_contact_date: str | None = None
    follow_up_date: str | None = None


class ActivityCreate(BaseModel):
    activity_type: Literal["call", "email", "note"] = "note"
    note: str = Field(..., min_length=1)


class DraftRequest(BaseModel):
    template_type: Literal["auto", "intro", "proposal_followup", "closing", "checkin"] = "auto"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Qwerty Nova SMB CRM (Project 2A)", version="1.0.0", lifespan=lifespan)
logger = logging.getLogger("qwerty_nova_crm")
MAX_CSV_BYTES = 5 * 1024 * 1024


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error in CRM API: %s", type(exc).__name__)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})


def _safe_csv_cell(value: object) -> str:
    text = str(value if value is not None else "")
    if text and text[0] in ("=", "+", "-", "@"):
        return "'" + text
    return text


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "storage": "supabase-postgres" if database_url() else "sqlite"}


@app.get("/api/admin/config")
def admin_config() -> dict[str, str]:
    return {"googleClientId": google_client_id()}


@app.get("/api/admin/session")
def admin_session(request: Request) -> dict:
    return session_response(read_admin_session(request))


@app.post("/api/admin/login")
def admin_login(payload: AdminLoginRequest, request: Request, response: Response) -> dict:
    ident = payload.identifier or payload.username
    user = authenticate_admin_credentials(ident, payload.password)
    set_admin_cookie(response, request, **user)
    return session_response({"role": "admin", **user})


@app.post("/api/admin/google")
def admin_google_login(payload: GoogleAuthRequest, request: Request, response: Response) -> dict:
    user = authenticate_admin_google(payload.credential)
    set_admin_cookie(response, request, **user)
    return session_response({"role": "admin", **user})


@app.post("/api/admin/logout")
def admin_logout(request: Request, response: Response) -> dict:
    clear_admin_cookie(response, request)
    return session_response(None)


@app.get("/api/meta", dependencies=[Depends(admin_required)])
def get_meta() -> dict[str, object]:
    return {"stages": STAGES, "services": KAEVRON_SERVICES}


@app.post("/api/sync-quotes", dependencies=[Depends(admin_required)])
def sync_quotes() -> dict[str, int]:
    with db_session() as (conn, is_pg):
        if not is_pg:
            return {"synced": 0}
        return {"synced": sync_1a_quotes_pg(conn)}


@app.get("/api/deals", dependencies=[Depends(admin_required)])
def list_deals() -> list[dict]:
    with db_session() as (conn, is_pg):
        if is_pg:
            sync_1a_quotes_pg(conn)
        rows = conn.execute("SELECT * FROM crm_deals ORDER BY id DESC").fetchall()
        return enrich_deals_batch(conn, rows, is_pg)


@app.post("/api/deals", status_code=201, dependencies=[Depends(admin_required)])
def create_deal(payload: DealCreate) -> dict:
    ts = now_iso()
    last_contact = payload.last_contact_date or ts[:10]
    with db_session() as (conn, is_pg):
        p = "%s" if is_pg else "?"
        lead_id = next_lead_id(conn, is_pg)
        sql = (
            f"INSERT INTO crm_deals (lead_id, source_quote_id, name, company, email, phone, source, "
            f"service_name, deal_value, stage, last_contact_date, follow_up_date, created_at, updated_at) "
            f"VALUES ({p}, NULL, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})"
        )
        params = (
            lead_id,
            payload.name.strip(),
            payload.company.strip(),
            payload.email.strip(),
            payload.phone.strip(),
            payload.source.strip() or "Website",
            payload.service_name.strip() or "Business website",
            payload.deal_value,
            payload.stage,
            last_contact,
            payload.follow_up_date.strip(),
            ts,
            ts,
        )
        if is_pg:
            deal_id = conn.execute(sql + " RETURNING id", params).fetchone()["id"]
        else:
            deal_id = conn.execute(sql, params).lastrowid

        conn.execute(
            f"INSERT INTO crm_activities (deal_id, activity_type, note, created_at) VALUES ({p}, {p}, {p}, {p})",
            (deal_id, "note", f"Deal created in stage '{payload.stage}'", ts),
        )
        row = conn.execute(f"SELECT * FROM crm_deals WHERE id = {p}", (deal_id,)).fetchone()
        return enrich_deal(conn, row, is_pg)


@app.patch("/api/deals/{deal_id}", dependencies=[Depends(admin_required)])
def update_deal(deal_id: int, payload: DealUpdate) -> dict:
    with db_session() as (conn, is_pg):
        p = "%s" if is_pg else "?"
        existing = conn.execute(f"SELECT * FROM crm_deals WHERE id = {p}", (deal_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Deal not found")

        updates = payload.model_dump(exclude_unset=True)
        if not updates:
            return enrich_deal(conn, existing, is_pg)

        old_stage = existing["stage"]
        updates["updated_at"] = now_iso()
        set_clause = ", ".join(f"{col} = {p}" for col in updates.keys())
        conn.execute(f"UPDATE crm_deals SET {set_clause} WHERE id = {p}", list(updates.values()) + [deal_id])

        if "stage" in updates and updates["stage"] != old_stage:
            conn.execute(
                f"INSERT INTO crm_activities (deal_id, activity_type, note, created_at) VALUES ({p}, {p}, {p}, {p})",
                (deal_id, "note", f"Stage moved: {old_stage} -> {updates['stage']}", now_iso()),
            )

        updated = conn.execute(f"SELECT * FROM crm_deals WHERE id = {p}", (deal_id,)).fetchone()
        return enrich_deal(conn, updated, is_pg)


@app.delete("/api/deals/{deal_id}", dependencies=[Depends(admin_required)])
def delete_deal(deal_id: int) -> dict[str, bool]:
    with db_session() as (conn, is_pg):
        p = "%s" if is_pg else "?"
        cur = conn.execute(f"DELETE FROM crm_deals WHERE id = {p}", (deal_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Deal not found")
        return {"deleted": True}


@app.post("/api/deals/{deal_id}/activities", status_code=201, dependencies=[Depends(admin_required)])
def add_activity(deal_id: int, payload: ActivityCreate) -> dict:
    ts = now_iso()
    with db_session() as (conn, is_pg):
        p = "%s" if is_pg else "?"
        existing = conn.execute(f"SELECT * FROM crm_deals WHERE id = {p}", (deal_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Deal not found")

        conn.execute(
            f"INSERT INTO crm_activities (deal_id, activity_type, note, created_at) VALUES ({p}, {p}, {p}, {p})",
            (deal_id, payload.activity_type, payload.note.strip(), ts),
        )
        conn.execute(
            f"UPDATE crm_deals SET last_contact_date = {p}, updated_at = {p} WHERE id = {p}",
            (ts[:10], ts, deal_id),
        )
        updated = conn.execute(f"SELECT * FROM crm_deals WHERE id = {p}", (deal_id,)).fetchone()
        return enrich_deal(conn, updated, is_pg)


@app.post("/api/deals/{deal_id}/draft-followup", dependencies=[Depends(admin_required)])
def draft_followup(deal_id: int, payload: DraftRequest) -> dict[str, str]:
    with db_session() as (conn, is_pg):
        p = "%s" if is_pg else "?"
        row = conn.execute(f"SELECT * FROM crm_deals WHERE id = {p}", (deal_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Deal not found")
        return generate_ai_followup_draft(enrich_deal(conn, row, is_pg), payload.template_type)


@app.get("/api/pipeline/summary", dependencies=[Depends(admin_required)])
def pipeline_summary() -> dict:
    with db_session() as (conn, is_pg):
        if is_pg:
            sync_1a_quotes_pg(conn)
        rows = conn.execute("SELECT * FROM crm_deals").fetchall()
        return compute_pipeline_summary([dict(r) for r in rows])


@app.get("/api/follow-ups", dependencies=[Depends(admin_required)])
def list_follow_ups() -> list[dict]:
    status_priority = {"overdue": 0, "due_today": 1, "upcoming": 2}
    items: list[dict] = []

    with db_session() as (conn, is_pg):
        if is_pg:
            sync_1a_quotes_pg(conn)
        rows = conn.execute("SELECT * FROM crm_deals").fetchall()

    for row in rows:
        deal = dict(row)
        classification = classify_followup(deal)
        status = classification["status"]
        if status not in status_priority:
            continue

        items.append(
            {
                "deal_id": deal["id"],
                "name": deal["name"],
                "company": deal["company"],
                "email": deal["email"],
                "phone": deal["phone"],
                "stage": deal["stage"],
                "follow_up_date": classification["follow_up_date"],
                "status": status,
                "days_overdue": classification["days_overdue"],
            }
        )

    items.sort(
        key=lambda item: (
            status_priority[item["status"]],
            item["follow_up_date"],
            item["deal_id"],
        )
    )
    return items


@app.post("/api/leads/import", dependencies=[Depends(admin_required)])
async def import_leads_csv(file: UploadFile = File(...)) -> dict[str, int]:
    raw = await file.read(MAX_CSV_BYTES + 1)
    if len(raw) > MAX_CSV_BYTES:
        raise HTTPException(status_code=413, detail="CSV file exceeds 5 MB limit")
    if not raw.strip():
        raise HTTPException(status_code=400, detail="Uploaded CSV file is empty")
    text = raw.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise HTTPException(status_code=400, detail="CSV header row is missing")

    imported = 0
    skipped = 0
    ts = now_iso()

    with db_session() as (conn, is_pg):
        p = "%s" if is_pg else "?"
        for raw_row in reader:
            row = {k.strip().lower().replace(" ", "_"): (v or "").strip() for k, v in raw_row.items() if k}
            name = row.get("name", "")
            company = row.get("company", "")
            if not name or not company:
                skipped += 1
                continue

            stage = row.get("stage", "New")
            if stage not in STAGES:
                stage = "New"

            try:
                deal_value = float(row.get("deal_value") or 0)
            except ValueError:
                deal_value = 0.0

            lead_id = next_lead_id(conn, is_pg)
            sql = (
                f"INSERT INTO crm_deals (lead_id, source_quote_id, name, company, email, phone, source, "
                f"service_name, deal_value, stage, last_contact_date, follow_up_date, created_at, updated_at) "
                f"VALUES ({p}, NULL, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})"
            )
            params = (
                lead_id,
                name,
                company,
                row.get("email", ""),
                row.get("phone", ""),
                row.get("source", "CSV Import") or "CSV Import",
                row.get("service_name", "Business website") or "Business website",
                deal_value,
                stage,
                row.get("last_contact_date", ts[:10]) or ts[:10],
                row.get("follow_up_date", ""),
                ts,
                ts,
            )
            if is_pg:
                deal_id = conn.execute(sql + " RETURNING id", params).fetchone()["id"]
            else:
                deal_id = conn.execute(sql, params).lastrowid

            conn.execute(
                f"INSERT INTO crm_activities (deal_id, activity_type, note, created_at) VALUES ({p}, {p}, {p}, {p})",
                (deal_id, "note", "Imported via CSV", ts),
            )
            imported += 1

    return {"imported": imported, "skipped": skipped}


@app.get("/api/leads/export", dependencies=[Depends(admin_required)])
def export_leads_csv() -> Response:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["name", "company", "email", "phone", "source", "deal value", "stage", "last contact date"])

    with db_session() as (conn, _is_pg):
        rows = conn.execute("SELECT * FROM crm_deals ORDER BY id ASC").fetchall()
        for r in rows:
            writer.writerow([
                _safe_csv_cell(r["name"]),
                _safe_csv_cell(r["company"]),
                _safe_csv_cell(r["email"]),
                _safe_csv_cell(r["phone"]),
                _safe_csv_cell(r["source"]),
                r["deal_value"],
                _safe_csv_cell(r["stage"]),
                _safe_csv_cell(r["last_contact_date"]),
            ])

    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=qwerty_nova_leads.csv"},
    )


if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
def serve_index() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")
