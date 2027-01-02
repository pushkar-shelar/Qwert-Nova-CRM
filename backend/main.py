"""Standalone FastAPI app for Qwerty Nova SMB CRM (Project 2A)."""

from __future__ import annotations

import csv
import io
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .auth import (
    AdminLoginRequest,
    GoogleAuthRequest,
    admin_required,
    authenticate_admin_credentials,
    authenticate_admin_google,
    check_login_rate_limit,
    clear_admin_cookie,
    clear_login_failures,
    google_client_id,
    read_admin_session,
    record_login_failure,
    session_response,
    set_admin_cookie,
)
from .db import (
    database_url,
    db_session,
    enrich_deal,
    enrich_deals_batch,
    init_db,
    next_lead_id,
    now_iso,
    push_stage_to_1a_quote,
    sync_1a_quotes_pg,
)
from .logic import (
    CLOSED_STAGES,
    KAEVRON_SERVICES,
    STAGES,
    classify_followup,
    compute_pipeline_summary,
    generate_ai_followup_draft,
    normalize_csv_header,
    normalize_email_key,
    normalize_name_company_key,
    parse_csv_deal_value,
    sanitize_csv_cell,
    unescape_csv_formula_prefix,
    validate_csv_iso_date,
    validate_csv_stage,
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
    loss_reason: str = ""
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
    loss_reason: str | None = None
    last_contact_date: str | None = None
    follow_up_date: str | None = None


class ActivityCreate(BaseModel):
    activity_type: Literal["call", "email", "note"] = "note"
    note: str = Field(..., min_length=1)


class DraftRequest(BaseModel):
    template_type: Literal["auto", "intro", "proposal_followup", "closing", "checkin"] = Field(
        default="auto",
        description=(
            "Follow-up draft template to generate. When set to 'auto', maps from the deal stage: "
            "New -> 'intro', Contacted/Proposal Sent -> 'proposal_followup', "
            "Negotiation -> 'closing', Closed-Won/Closed-Lost -> 'checkin'."
        ),
        examples=["auto", "proposal_followup"],
    )


class FollowUpItem(BaseModel):
    deal_id: int = Field(..., description="Unique deal ID.")
    name: str = Field(..., description="Primary contact name.")
    company: str = Field(..., description="Company name.")
    email: str = Field(..., description="Contact email address.")
    phone: str = Field(..., description="Contact phone number.")
    stage: str = Field(..., description="Current CRM pipeline stage.")
    follow_up_date: str = Field(..., description="Normalized scheduled follow-up date (YYYY-MM-DD).")
    status: Literal["overdue", "due_today", "upcoming"] = Field(
        ..., description="Urgency classification computed against the local server date."
    )
    days_overdue: int = Field(..., ge=0, description="Days past due (0 when due today or upcoming).")


class DraftResponse(BaseModel):
    template_type: Literal["intro", "proposal_followup", "closing", "checkin"] = Field(
        ..., description="Resolved template type used to generate the draft (never 'auto')."
    )
    subject: str = Field(..., description="Generated email subject line.")
    body: str = Field(..., description="Generated email body text.")
    mode: Literal["gemini-ai", "template"] = Field(
        ...,
        description="Generation mode: 'gemini-ai' when Gemini succeeds, or 'template' fallback.",
    )


class StageSummary(BaseModel):
    stage: str = Field(..., description="CRM pipeline stage name.")
    probability: float = Field(..., description="Stage win probability between 0.0 and 1.0.")
    count: int = Field(..., ge=0, description="Number of deals currently in this stage.")
    raw_value: float = Field(..., description="Sum of deal_value for deals in this stage.")
    weighted_value: float = Field(..., description="Sum of deal_value * probability for deals in this stage.")


class SourceSummary(BaseModel):
    source: str = Field(..., description="Lead source display name (blank sources grouped as 'Unknown').")
    total_deals: int = Field(..., ge=0, description="Total deals from this source.")
    won_deals: int = Field(..., ge=0, description="Closed-Won deals from this source.")
    lost_deals: int = Field(..., ge=0, description="Closed-Lost deals from this source.")
    open_deals: int = Field(..., ge=0, description="Open (non-closed) deals from this source.")
    won_revenue: float = Field(..., description="Total Closed-Won revenue from this source, rounded to 2 decimals.")
    conversion_rate: float = Field(
        ..., description="Won-deal conversion percentage ((won_deals / total_deals) * 100), rounded to 1 decimal."
    )


class PipelineSummary(BaseModel):
    total_deals: int = Field(..., ge=0, description="Total number of deals across all stages.")
    open_pipeline_value: float = Field(
        ..., description="Unweighted sum of deal_value for open deals, rounded to 2 decimals."
    )
    weighted_pipeline_value: float = Field(
        ..., description="Probability-weighted sum of deal_value for open deals, rounded to 2 decimals."
    )
    closed_won_revenue: float = Field(
        ..., description="Total Closed-Won revenue (reported separately from open pipeline), rounded to 2 decimals."
    )
    closed_lost_value: float = Field(
        ..., description="Total Closed-Lost deal value, rounded to 2 decimals."
    )
    win_rate: float = Field(0.0, description="Closed-Won percentage out of decided (Won + Lost) deals.")
    avg_deal_value: float = Field(0.0, description="Average deal value across all deals.")
    by_stage: list[StageSummary] = Field(
        ..., description="Pipeline totals for all 6 stages in pipeline order."
    )
    by_source: list[SourceSummary] = Field(
        ...,
        description="Source conversion metrics grouped case-insensitively and sorted by total_deals desc, won_revenue desc, source asc.",
    )


class CsvFeedbackItem(BaseModel):
    row: int = Field(..., ge=1, description="1-based CSV row number (1 = header, data rows start at 2).")
    field: str = Field(..., description="Canonical field name associated with the error or warning.")
    message: str = Field(..., description="Human-readable error or warning message.")


class CsvImportResponse(BaseModel):
    imported: int = Field(..., ge=0, description="Number of deals inserted.")
    skipped: int = Field(..., ge=0, description="Number of data rows skipped due to validation errors or duplicates.")
    errors: list[CsvFeedbackItem] = Field(
        ..., description="Validation failures that caused rows to be skipped."
    )
    warnings: list[CsvFeedbackItem] = Field(
        ...,
        description="Skipped duplicate notices and non-blocking warnings (duplicate aliases, stage normalization, closed-deal follow-up dates).",
    )


OPENAPI_TAGS: list[dict[str, str]] = [
    {"name": "CRM", "description": "Health, metadata, Project 1A quote sync, deals, and activity timeline."},
    {"name": "Follow-ups", "description": "Scheduled follow-up reminders classified by urgency."},
    {"name": "AI Drafts", "description": "Personalized follow-up email drafts using Gemini AI with template fallback."},
    {"name": "Analytics", "description": "Weighted pipeline forecasting, stage totals, and source conversion analytics."},
    {"name": "CSV", "description": "Bulk lead CSV import (with validation and deduplication) and round-trip CSV export."},
]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Qwerty Nova SMB CRM (Project 2A)",
    version="1.0.0",
    description=(
        "Standalone FastAPI backend for Qwerty Nova's SMB CRM, Lead Pipeline & Follow-Up Automator. "
        "Supports local SQLite or Supabase Postgres (with Project 1A quote sync) and admin-only authentication."
    ),
    openapi_tags=OPENAPI_TAGS,
    lifespan=lifespan,
)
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


@app.get("/api/health", tags=["CRM"])
def health(check_db: bool = Query(default=False)) -> dict[str, str]:
    storage = "supabase-postgres" if database_url() else "sqlite"
    if not check_db:
        return {"status": "ok", "storage": storage}
    try:
        with db_session() as (conn, _is_pg):
            conn.execute("SELECT 1").fetchone()
        return {"status": "ok", "storage": storage, "db": "ok"}
    except Exception as exc:
        logger.warning("Database health check failed: %s", type(exc).__name__)
        raise HTTPException(status_code=503, detail="Database unavailable") from exc


@app.get("/api/admin/config", tags=["CRM"])
def admin_config() -> dict[str, str]:
    return {"googleClientId": google_client_id()}


@app.get("/api/admin/session", tags=["CRM"])
def admin_session(request: Request) -> dict:
    return session_response(read_admin_session(request))


@app.post("/api/admin/login", tags=["CRM"])
def admin_login(payload: AdminLoginRequest, request: Request, response: Response) -> dict:
    check_login_rate_limit(request)
    ident = payload.identifier or payload.username
    try:
        user = authenticate_admin_credentials(ident, payload.password)
    except HTTPException as exc:
        if exc.status_code in (401, 403):
            record_login_failure(request)
        raise
    clear_login_failures(request)
    set_admin_cookie(response, request, **user)
    return session_response({"role": "admin", **user})


@app.post("/api/admin/google", tags=["CRM"])
def admin_google_login(payload: GoogleAuthRequest, request: Request, response: Response) -> dict:
    check_login_rate_limit(request)
    try:
        user = authenticate_admin_google(payload.credential)
    except HTTPException as exc:
        if exc.status_code in (401, 403):
            record_login_failure(request)
        raise
    clear_login_failures(request)
    set_admin_cookie(response, request, **user)
    return session_response({"role": "admin", **user})


@app.post("/api/admin/logout", tags=["CRM"])
def admin_logout(request: Request, response: Response) -> dict:
    clear_admin_cookie(response, request)
    return session_response(None)


@app.get("/api/meta", tags=["CRM"], dependencies=[Depends(admin_required)])
def get_meta() -> dict[str, object]:
    return {"stages": STAGES, "services": KAEVRON_SERVICES}


@app.post("/api/sync-quotes", tags=["CRM"], dependencies=[Depends(admin_required)])
def sync_quotes() -> dict[str, int]:
    with db_session() as (conn, is_pg):
        if not is_pg:
            return {"synced": 0}
        return {"synced": sync_1a_quotes_pg(conn, force=True)}


@app.get("/api/deals", tags=["CRM"], dependencies=[Depends(admin_required)])
def list_deals(
    stage: str | None = Query(default=None),
    source: str | None = Query(default=None),
    q: str | None = Query(default=None),
    limit: int | None = Query(default=None, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> list[dict]:
    with db_session() as (conn, is_pg):
        if is_pg:
            sync_1a_quotes_pg(conn)
        p = "%s" if is_pg else "?"
        clauses: list[str] = []
        params: list[Any] = []
        if stage:
            clauses.append(f"stage = {p}")
            params.append(stage.strip())
        if source:
            clauses.append(f"LOWER(source) = LOWER({p})")
            params.append(source.strip())
        if q:
            like = f"%{q.strip()}%"
            op = "ILIKE" if is_pg else "LIKE"
            clauses.append(f"(name {op} {p} OR company {op} {p} OR email {op} {p} OR lead_id {op} {p})")
            params.extend([like, like, like, like])
        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        limit_sql = f"LIMIT {int(limit)} OFFSET {int(offset)}" if limit is not None else ""
        rows = conn.execute(f"SELECT * FROM crm_deals {where_sql} ORDER BY id DESC {limit_sql}", params).fetchall()
        return enrich_deals_batch(conn, rows, is_pg)


@app.post("/api/deals", status_code=201, tags=["CRM"], dependencies=[Depends(admin_required)])
def create_deal(payload: DealCreate) -> dict:
    ts = now_iso()
    last_contact = payload.last_contact_date or ts[:10]
    with db_session() as (conn, is_pg):
        p = "%s" if is_pg else "?"
        lead_id = next_lead_id(conn, is_pg)
        sql = (
            f"INSERT INTO crm_deals (lead_id, source_quote_id, name, company, email, phone, source, "
            f"service_name, deal_value, stage, loss_reason, last_contact_date, follow_up_date, created_at, updated_at) "
            f"VALUES ({p}, NULL, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})"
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
            payload.loss_reason.strip(),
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


@app.patch("/api/deals/{deal_id}", tags=["CRM"], dependencies=[Depends(admin_required)])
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
            if is_pg and existing["source_quote_id"]:
                push_stage_to_1a_quote(conn, existing["source_quote_id"], updates["stage"])

        updated = conn.execute(f"SELECT * FROM crm_deals WHERE id = {p}", (deal_id,)).fetchone()
        return enrich_deal(conn, updated, is_pg)


@app.delete("/api/deals/{deal_id}", tags=["CRM"], dependencies=[Depends(admin_required)])
def delete_deal(deal_id: int) -> dict[str, bool]:
    with db_session() as (conn, is_pg):
        p = "%s" if is_pg else "?"
        cur = conn.execute(f"DELETE FROM crm_deals WHERE id = {p}", (deal_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Deal not found")
        return {"deleted": True}


@app.post("/api/deals/{deal_id}/activities", status_code=201, tags=["CRM"], dependencies=[Depends(admin_required)])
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


@app.post(
    "/api/deals/{deal_id}/draft-followup",
    tags=["AI Drafts"],
    summary="Generate follow-up email draft",
    response_model=None,
    dependencies=[Depends(admin_required)],
    responses={
        200: {
            "model": DraftResponse,
            "description": "Generated follow-up email draft (Gemini AI or deterministic template fallback).",
        },
        404: {
            "description": "No deal exists for the given deal_id.",
            "content": {"application/json": {"example": {"detail": "Deal not found"}}},
        },
        422: {
            "description": "Invalid deal_id path parameter or unsupported template_type value.",
        },
    },
)
def draft_followup(deal_id: int, payload: DraftRequest) -> dict[str, str]:
    """Generate a personalized follow-up draft for a deal.

    Uses Gemini (`gemini-2.0-flash`, 8s timeout) when the server-side `GEMINI_API_KEY`
    environment variable is configured (sent via the `x-goog-api-key` header). Automatically
    falls back to deterministic templates (`mode: "template"`) when the key is missing,
    the upstream request fails, or Gemini returns invalid/unsafe JSON.
    """
    with db_session() as (conn, is_pg):
        p = "%s" if is_pg else "?"
        row = conn.execute(f"SELECT * FROM crm_deals WHERE id = {p}", (deal_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Deal not found")
        return generate_ai_followup_draft(enrich_deal(conn, row, is_pg), payload.template_type)


@app.get(
    "/api/pipeline/summary",
    tags=["Analytics"],
    summary="Get pipeline forecast and source conversion summary",
    response_model=None,
    dependencies=[Depends(admin_required)],
    responses={
        200: {
            "model": PipelineSummary,
            "description": "Weighted pipeline KPIs, per-stage breakdown, and per-source conversion analytics.",
        },
    },
)
def pipeline_summary() -> dict:
    """Compute open/weighted pipeline metrics, per-stage totals, and source conversion rates.

    Closed-Won revenue is reported separately from open weighted pipeline. Blank or whitespace
    sources are grouped under `"Unknown"` using case-insensitive matching. When running on
    Postgres, syncs new Project 1A quotes before computing the summary.
    """
    with db_session() as (conn, is_pg):
        if is_pg:
            sync_1a_quotes_pg(conn)
        rows = conn.execute("SELECT * FROM crm_deals").fetchall()
        return compute_pipeline_summary([dict(r) for r in rows])


@app.get(
    "/api/follow-ups",
    tags=["Follow-ups"],
    summary="List scheduled open follow-ups",
    response_model=None,
    dependencies=[Depends(admin_required)],
    responses={
        200: {
            "model": list[FollowUpItem],
            "description": "Open deals with valid follow_up_date sorted by overdue, due_today, upcoming.",
        },
    },
)
def list_follow_ups() -> list[dict]:
    """Return active open deals with valid `follow_up_date` values classified against local server date.

    Excludes `Closed-Won`, `Closed-Lost`, blank dates, and unparseable dates. Sorted by urgency
    (`overdue`, `due_today`, `upcoming`), then `follow_up_date` ascending, then `deal_id` ascending.
    When running on Postgres, syncs new Project 1A quotes before querying.
    """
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


@app.post(
    "/api/leads/import",
    tags=["CSV"],
    summary="Import leads from CSV",
    response_model=None,
    dependencies=[Depends(admin_required)],
    responses={
        200: {
            "model": CsvImportResponse,
            "description": "Import summary with inserted/skipped counts, validation errors, and warnings.",
        },
        400: {
            "description": "Empty file, malformed CSV syntax, missing header row, or missing required columns.",
            "content": {
                "application/json": {
                    "examples": {
                        "empty": {
                            "summary": "Empty CSV",
                            "value": {"detail": "CSV file is empty or missing a header row."},
                        },
                        "missing_columns": {
                            "summary": "Missing required headers",
                            "value": {"detail": "CSV is missing required column(s): name, company."},
                        },
                        "invalid_format": {
                            "summary": "Malformed CSV syntax",
                            "value": {"detail": "Invalid CSV file format: unexpected end of data"},
                        },
                    }
                }
            },
        },
        422: {
            "description": "Missing multipart 'file' form field.",
        },
    },
)
async def import_leads_csv(
    file: UploadFile = File(...),
    default_service: str = Form("Business website"),
    on_duplicate: Literal["skip", "update"] = Form("skip"),
    auto_convert_dates: bool = Form(False),
) -> dict[str, Any]:
    """Bulk-import leads from a UTF-8/UTF-8-SIG CSV file.

    Normalizes headers (strips BOM/whitespace, lowercases, collapses whitespace/hyphens to `_`)
    and maps common aliases (e.g., `amount`/`value` -> `deal_value`). Requires `name` and `company`
    columns; accepts optional `email`, `phone`, `source`, `service_name`, `deal_value`, `stage`,
    `last_contact_date`, and `follow_up_date`. Rejects negative, malformed, or non-finite deal
    values, unknown stages, and non-`YYYY-MM-DD` dates per row in `errors`. Deduplicates by
    normalized `email` and `name + company` (reporting skipped duplicates in `warnings`).
    """
    raw = await file.read(MAX_CSV_BYTES + 1)
    if len(raw) > MAX_CSV_BYTES:
        raise HTTPException(status_code=413, detail="CSV file exceeds 5 MB limit")
    text = raw.decode("utf-8-sig", errors="replace")
    if not text.strip():
        raise HTTPException(status_code=400, detail="CSV file is empty or missing a header row.")

    try:
        all_rows = list(csv.reader(io.StringIO(text, newline="")))
    except csv.Error as exc:
        raise HTTPException(status_code=400, detail=f"Invalid CSV file format: {exc}") from exc

    if not all_rows or not any(cell.strip() for cell in all_rows[0]):
        raise HTTPException(status_code=400, detail="CSV file is empty or missing a header row.")

    raw_headers = all_rows[0]
    normalized_headers = [normalize_csv_header(h) for h in raw_headers]

    missing_required = [col for col in ("name", "company") if col not in normalized_headers]
    if missing_required:
        raise HTTPException(
            status_code=400,
            detail=f"CSV is missing required column(s): {', '.join(missing_required)}.",
        )

    errors: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    seen_headers: set[str] = set()
    for col in normalized_headers:
        if col and col in seen_headers:
            warnings.append(
                {
                    "row": 1,
                    "field": col,
                    "message": f"Multiple columns map to '{col}'; first non-empty value per row will be used.",
                }
            )
        elif col:
            seen_headers.add(col)

    imported = 0
    skipped = 0
    ts = now_iso()

    text_unescape_fields = frozenset({
        "name",
        "company",
        "email",
        "phone",
        "source",
        "stage",
        "last_contact_date",
        "service_name",
        "follow_up_date",
    })

    with db_session() as (conn, is_pg):
        p = "%s" if is_pg else "?"
        existing_rows = conn.execute("SELECT name, company, email FROM crm_deals").fetchall()
        existing_emails: set[str] = set()
        existing_name_companies: set[tuple[str, str]] = set()
        for existing in existing_rows:
            email_k = normalize_email_key(existing["email"])
            if email_k:
                existing_emails.add(email_k)
            existing_name_companies.add(normalize_name_company_key(existing["name"], existing["company"]))

        for row_num, values in enumerate(all_rows[1:], start=2):
            if not any((v or "").strip() for v in values):
                continue

            row: dict[str, str] = {}
            for idx, key in enumerate(normalized_headers):
                if not key:
                    continue
                val = (values[idx] if idx < len(values) else "").strip()
                if key in text_unescape_fields:
                    val = unescape_csv_formula_prefix(val)
                if key not in row or (not row[key] and val):
                    row[key] = val

            row_errors: list[dict[str, Any]] = []
            row_warnings: list[dict[str, Any]] = []

            name = row.get("name", "")
            company = row.get("company", "")
            if not name:
                row_errors.append({"row": row_num, "field": "name", "message": "Missing required field 'name'."})
            if not company:
                row_errors.append({"row": row_num, "field": "company", "message": "Missing required field 'company'."})

            deal_value, value_err = parse_csv_deal_value(row.get("deal_value", ""))
            if value_err:
                row_errors.append({"row": row_num, "field": "deal_value", "message": value_err})

            stage, stage_warn, stage_err = validate_csv_stage(row.get("stage", ""))
            if stage_err:
                row_errors.append({"row": row_num, "field": "stage", "message": stage_err})
            elif stage_warn:
                row_warnings.append({"row": row_num, "field": "stage", "message": stage_warn})

            last_contact_date, lcd_err = validate_csv_iso_date(
                row.get("last_contact_date", ""),
                "last_contact_date",
                default=ts[:10],
                auto_convert_dates=auto_convert_dates,
            )
            if lcd_err:
                row_errors.append({"row": row_num, "field": "last_contact_date", "message": lcd_err})

            follow_up_date, fud_err = validate_csv_iso_date(
                row.get("follow_up_date", ""),
                "follow_up_date",
                default="",
                auto_convert_dates=auto_convert_dates,
            )
            if fud_err:
                row_errors.append({"row": row_num, "field": "follow_up_date", "message": fud_err})

            if row_errors:
                errors.extend(row_errors)
                skipped += 1
                continue

            email = row.get("email", "")
            email_key = normalize_email_key(email)
            name_company_key = normalize_name_company_key(name, company)

            is_dup_email = bool(email_key and email_key in existing_emails)
            is_dup_nc = name_company_key in existing_name_companies
            if is_dup_email or is_dup_nc:
                if on_duplicate == "update":
                    if is_dup_email:
                        existing_row = conn.execute(
                            f"SELECT id FROM crm_deals WHERE LOWER(TRIM(email)) = {p} LIMIT 1",
                            (email_key,),
                        ).fetchone()
                    else:
                        existing_row = conn.execute(
                            f"SELECT id FROM crm_deals WHERE LOWER(TRIM(name)) = {p} AND LOWER(TRIM(company)) = {p} LIMIT 1",
                            name_company_key,
                        ).fetchone()
                    if existing_row:
                        did = existing_row["id"] if is_pg else existing_row[0]
                        conn.execute(
                            f"UPDATE crm_deals SET deal_value = {p}, stage = {p}, last_contact_date = {p}, "
                            f"follow_up_date = {p}, updated_at = {p} WHERE id = {p}",
                            (deal_value, stage, last_contact_date, follow_up_date, ts, did),
                        )
                        warnings.append({
                            "row": row_num,
                            "field": "email" if is_dup_email else "name,company",
                            "message": f"Updated existing lead '{name}' at '{company}'.",
                        })
                        imported += 1
                        continue
                warnings.append(
                    {
                        "row": row_num,
                        "field": "email" if is_dup_email else "name,company",
                        "message": (
                            f"Skipped duplicate lead with existing email '{email}'."
                            if is_dup_email
                            else f"Skipped duplicate lead '{name}' at '{company}'."
                        ),
                    }
                )
                skipped += 1
                continue

            if stage in CLOSED_STAGES and follow_up_date:
                row_warnings.append(
                    {
                        "row": row_num,
                        "field": "follow_up_date",
                        "message": (
                            f"Deal is in closed stage '{stage}'; follow_up_date "
                            f"'{follow_up_date}' will be ignored in follow-up reminders."
                        ),
                    }
                )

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
                email,
                row.get("phone", ""),
                row.get("source", "") or "CSV Import",
                row.get("service_name", "") or (default_service.strip() or "Business website"),
                deal_value,
                stage,
                last_contact_date,
                follow_up_date,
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
            if email_key:
                existing_emails.add(email_key)
            existing_name_companies.add(name_company_key)
            warnings.extend(row_warnings)
            imported += 1

    return {"imported": imported, "skipped": skipped, "errors": errors, "warnings": warnings}


@app.get(
    "/api/leads/export",
    tags=["CSV"],
    summary="Export deals to CSV",
    response_class=Response,
    dependencies=[Depends(admin_required)],
    responses={
        200: {
            "description": "Downloadable 10-column CSV file (`qwerty_nova_leads.csv`).",
            "content": {
                "text/csv": {
                    "schema": {"type": "string"},
                    "example": (
                        "name,company,email,phone,source,deal value,stage,last contact date,service_name,follow_up_date\n"
                        "Neha Verma,Apex Manufacturing,neha@apexmfg.example,+91-98111-22001,Website,120000.0,New,2026-12-27,AI chatbot,2026-12-31\n"
                    ),
                }
            },
            "headers": {
                "Content-Disposition": {
                    "description": "Attachment filename header.",
                    "schema": {
                        "type": "string",
                        "example": "attachment; filename=qwerty_nova_leads.csv",
                    },
                }
            },
        }
    },
)
def export_leads_csv() -> Response:
    """Export all deals ordered by `id ASC` as a downloadable 10-column CSV (`qwerty_nova_leads.csv`).

    Columns in order: `name`, `company`, `email`, `phone`, `source`, `deal value`, `stage`,
    `last contact date`, `service_name`, `follow_up_date`. Compatible with `POST /api/leads/import`
    for lossless round-tripping into an empty database.
    """
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([
        "name",
        "company",
        "email",
        "phone",
        "source",
        "deal value",
        "stage",
        "last contact date",
        "service_name",
        "follow_up_date",
    ])

    with db_session() as (conn, _is_pg):
        rows = conn.execute("SELECT * FROM crm_deals ORDER BY id ASC").fetchall()
        for r in rows:
            writer.writerow([
                sanitize_csv_cell(r["name"]),
                sanitize_csv_cell(r["company"]),
                sanitize_csv_cell(r["email"]),
                sanitize_csv_cell(r["phone"]),
                sanitize_csv_cell(r["source"]),
                r["deal_value"],
                sanitize_csv_cell(r["stage"]),
                sanitize_csv_cell(r["last_contact_date"]),
                sanitize_csv_cell(r["service_name"]),
                sanitize_csv_cell(r["follow_up_date"]),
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
