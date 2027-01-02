"""Core CRM business rules from Project 2A Brief: stages, scoring, forecast math, and drafts."""

from __future__ import annotations

from datetime import date, datetime
import json
import logging
import math
import os
import re
from typing import Any

import httpx

logger = logging.getLogger(__name__)

STAGES: list[str] = [
    "New",
    "Contacted",
    "Proposal Sent",
    "Negotiation",
    "Closed-Won",
    "Closed-Lost",
]

STAGE_PROBABILITY: dict[str, float] = {
    "New": 0.10,
    "Contacted": 0.25,
    "Proposal Sent": 0.50,
    "Negotiation": 0.75,
    "Closed-Won": 1.00,
    "Closed-Lost": 0.00,
}

QUOTE_STATUS_TO_STAGE: dict[str, str] = {
    "New": "New",
    "In review": "Contacted",
    "Quoted": "Proposal Sent",
    "Won": "Closed-Won",
    "Lost": "Closed-Lost",
}

STAGE_TO_QUOTE_STATUS: dict[str, str] = {
    "New": "New",
    "Contacted": "In review",
    "Proposal Sent": "Quoted",
    "Negotiation": "Quoted",
    "Closed-Won": "Won",
    "Closed-Lost": "Lost",
}

_SYSTEM_NOTE_PREFIXES: tuple[str, ...] = (
    "Stage moved:",
    "Deal created in stage",
    "Imported via CSV",
    "Synced from Project 1A:",
)
_ENGAGEMENT_WEIGHTS: dict[str, int] = {"call": 10, "email": 7, "note": 5}

# Seeded from Kaevron Technologies pricing card (Project 1A)
KAEVRON_SERVICES: list[dict[str, Any]] = [
    {"id": "website", "name": "Business website", "default_inr": 75000},
    {"id": "chatbot", "name": "AI chatbot", "default_inr": 135000},
    {"id": "automation", "name": "Workflow automation", "default_inr": 105000},
    {"id": "uiux", "name": "UI/UX design and branding", "default_inr": 70000},
    {"id": "webapp", "name": "Web application or custom portal", "default_inr": 250000},
    {"id": "voice", "name": "Voice AI agent", "default_inr": 180000},
]


def parse_iso_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.strip().replace("Z", "+00:00")).date()
    except ValueError:
        try:
            return date.fromisoformat(value.strip()[:10])
        except ValueError:
            return None


def compute_lead_score(
    deal_value: float,
    last_contact_date: str | None,
    activity_count: int,
    stage: str,
    today: date | None = None,
    activities: list[dict[str, Any]] | None = None,
) -> dict[str, int]:
    """Compute 0-100 lead score: deal size (40) + recency (30) + engagement (30)."""
    if stage == "Closed-Lost":
        return {"total": 0, "deal_size": 0, "recency": 0, "engagement": 0}

    ref_today = today or date.today()
    size_score = round(min(40.0, max(0.0, (deal_value / 200000.0) * 40.0)))

    parsed_contact = parse_iso_date(last_contact_date)
    if parsed_contact is None:
        recency_score = 10
    else:
        days_ago = max(0, (ref_today - parsed_contact).days)
        if days_ago <= 2:
            recency_score = 30
        elif days_ago <= 14:
            recency_score = max(5, 30 - (days_ago - 2) * 2)
        else:
            recency_score = 0

    if activities is not None:
        eng_pts = 0
        for act in activities:
            note = str(act.get("note") or "").strip().lower()
            if any(note.startswith(p.lower()) for p in _SYSTEM_NOTE_PREFIXES):
                continue
            atype = str(act.get("activity_type") or "note").lower()
            eng_pts += _ENGAGEMENT_WEIGHTS.get(atype, 5)
        engagement_score = min(30, max(0, eng_pts))
    else:
        engagement_score = min(30, max(0, activity_count * 8))

    total = min(100, size_score + recency_score + engagement_score)
    return {
        "total": total,
        "deal_size": size_score,
        "recency": recency_score,
        "engagement": engagement_score,
    }


def compute_pipeline_summary(deals: list[dict[str, Any]]) -> dict[str, Any]:
    """Weighted pipeline = sum(open deal value * stage probability); won revenue shown separately."""
    open_pipeline_total = 0.0
    weighted_pipeline_total = 0.0
    won_revenue_total = 0.0
    lost_revenue_total = 0.0

    by_stage: dict[str, dict[str, Any]] = {
        stage: {
            "stage": stage,
            "probability": STAGE_PROBABILITY[stage],
            "count": 0,
            "raw_value": 0.0,
            "weighted_value": 0.0,
        }
        for stage in STAGES
    }
    by_source: dict[str, dict[str, Any]] = {}

    for deal in deals:
        stage = deal["stage"]
        value = float(deal["deal_value"])
        prob = STAGE_PROBABILITY.get(stage, 0.0)
        weighted = value * prob

        if stage in by_stage:
            by_stage[stage]["count"] += 1
            by_stage[stage]["raw_value"] += value
            by_stage[stage]["weighted_value"] += weighted

        if stage == "Closed-Won":
            won_revenue_total += value
        elif stage == "Closed-Lost":
            lost_revenue_total += value
        else:
            open_pipeline_total += value
            weighted_pipeline_total += weighted

        raw_source = str(deal.get("source") or "").strip() or "Unknown"
        source_key = raw_source.casefold()
        if source_key not in by_source:
            by_source[source_key] = {
                "source": raw_source,
                "total_deals": 0,
                "won_deals": 0,
                "lost_deals": 0,
                "open_deals": 0,
                "won_revenue": 0.0,
                "conversion_rate": 0.0,
            }
        src = by_source[source_key]
        src["total_deals"] += 1
        if stage == "Closed-Won":
            src["won_deals"] += 1
            src["won_revenue"] += value
        elif stage == "Closed-Lost":
            src["lost_deals"] += 1
        else:
            src["open_deals"] += 1

    for src in by_source.values():
        total = src["total_deals"]
        src["won_revenue"] = round(src["won_revenue"], 2)
        src["conversion_rate"] = round((src["won_deals"] / total) * 100, 1) if total else 0.0

    won_count = by_stage["Closed-Won"]["count"]
    lost_count = by_stage["Closed-Lost"]["count"]
    decided_count = won_count + lost_count
    win_rate = round((won_count / decided_count) * 100, 1) if decided_count else 0.0
    total_val = sum(float(d["deal_value"]) for d in deals)
    avg_deal_value = round(total_val / len(deals), 2) if deals else 0.0

    return {
        "total_deals": len(deals),
        "open_pipeline_value": round(open_pipeline_total, 2),
        "weighted_pipeline_value": round(weighted_pipeline_total, 2),
        "closed_won_revenue": round(won_revenue_total, 2),
        "closed_lost_value": round(lost_revenue_total, 2),
        "win_rate": win_rate,
        "avg_deal_value": avg_deal_value,
        "by_stage": list(by_stage.values()),
        "by_source": sorted(
            by_source.values(),
            key=lambda x: (-x["total_deals"], -x["won_revenue"], x["source"].casefold()),
        ),
    }


CLOSED_STAGES: tuple[str, ...] = ("Closed-Won", "Closed-Lost")

_STAGE_BY_KEY: dict[str, str] = {stage.casefold(): stage for stage in STAGES}
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_CURRENCY_PREFIX_RE = re.compile(r"^(?:₹|inr|rs\.?)\s*", re.IGNORECASE)
_CSV_FORMULA_PREFIXES: tuple[str, ...] = ("=", "+", "-", "@", "\t", "\r", "\n")


def _starts_with_csv_formula_trigger(value: str) -> bool:
    """Return True if value begins with a spreadsheet formula trigger (optionally after spaces)."""
    return bool(value) and value.lstrip(" ").startswith(_CSV_FORMULA_PREFIXES)


def sanitize_csv_cell(value: Any) -> Any:
    """Neutralize spreadsheet formula triggers on exported CSV text cells (CWE-1236).

    Non-string values (e.g., numeric deal_value) and ordinary text are returned unchanged.
    Does not mutate database values.
    """
    if not isinstance(value, str):
        return value
    if _starts_with_csv_formula_trigger(value):
        return "'" + value
    return value


def unescape_csv_formula_prefix(value: str) -> str:
    """Remove one export-added leading apostrophe immediately followed by a formula trigger.

    Handles direct triggers (e.g. ``'=1+1``, ``'+91-98111-22001``) and triggers after leading
    spaces (e.g. ``'  =1+1``). Ordinary leading apostrophes (e.g. ``'O'Reilly``) are preserved.

    Inherent ambiguity: a user-entered literal value starting with ``'`` immediately followed
    by a formula trigger (or spaces + trigger), such as ``'=foo``, is indistinguishable from an
    export-escaped ``=foo`` and will lose that single leading apostrophe on re-import.
    """
    if len(value) >= 2 and value[0] == "'" and _starts_with_csv_formula_trigger(value[1:]):
        return value[1:]
    return value
_CSV_HEADER_ALIASES: dict[str, str] = {
    "contact_name": "name",
    "full_name": "name",
    "lead_name": "name",
    "company_name": "company",
    "organization": "company",
    "organisation": "company",
    "email_address": "email",
    "phone_number": "phone",
    "mobile": "phone",
    "lead_source": "source",
    "service": "service_name",
    "value": "deal_value",
    "amount": "deal_value",
    "deal_amount": "deal_value",
    "deal_size": "deal_value",
    "price": "deal_value",
    "budget": "deal_value",
    "pipeline_stage": "stage",
    "status": "stage",
    "last_contact": "last_contact_date",
    "last_contacted": "last_contact_date",
    "last_contacted_date": "last_contact_date",
    "follow_up": "follow_up_date",
    "followup_date": "follow_up_date",
    "followup": "follow_up_date",
    "next_follow_up": "follow_up_date",
    "next_follow_up_date": "follow_up_date",
}


def normalize_csv_header(header: str) -> str:
    """Normalize a CSV column header and map known aliases to canonical field names."""
    cleaned = header.lstrip("\ufeff").strip().lower()
    cleaned = re.sub(r"[\s\-]+", "_", cleaned)
    cleaned = re.sub(r"_+", "_", cleaned).strip("_")
    return _CSV_HEADER_ALIASES.get(cleaned, cleaned)


def parse_csv_deal_value(raw: str) -> tuple[float | None, str | None]:
    """Parse and validate a CSV deal value string. Returns (value, error_message)."""
    cleaned = (raw or "").strip()
    if not cleaned:
        return 0.0, None

    sign = ""
    if cleaned[0] in ("+", "-"):
        sign = cleaned[0]
        cleaned = cleaned[1:].strip()

    cleaned = _CURRENCY_PREFIX_RE.sub("", cleaned).strip()

    if cleaned and cleaned[0] in ("+", "-"):
        if sign:
            return None, f"Invalid deal_value '{raw}': malformed sign."
        sign = cleaned[0]
        cleaned = cleaned[1:].strip()

    if not cleaned:
        return None, f"Invalid deal_value '{raw}': missing numeric amount."

    no_commas = cleaned.replace(",", "")
    if not re.fullmatch(r"\d+(?:\.\d+)?|\.\d+", no_commas):
        return None, f"Invalid deal_value '{raw}': must be a valid finite number."

    if "," in cleaned and not re.fullmatch(
        r"(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3})(?:\.\d+)?",
        cleaned,
    ):
        return None, f"Invalid deal_value '{raw}': malformed thousands separators."

    try:
        value = float(f"{sign}{no_commas}")
    except ValueError:
        return None, f"Invalid deal_value '{raw}': must be a valid finite number."

    if not math.isfinite(value):
        return None, f"Invalid deal_value '{raw}': must be a finite number."
    if value < 0:
        return None, f"Invalid deal_value '{raw}': negative values are not allowed."

    return value, None


def validate_csv_stage(raw: str) -> tuple[str | None, str | None, str | None]:
    """Validate a CSV stage value. Returns (canonical_stage, warning_message, error_message)."""
    cleaned = (raw or "").strip()
    if not cleaned:
        return "New", None, None

    canonical = _STAGE_BY_KEY.get(cleaned.casefold())
    if canonical is None:
        return (
            None,
            None,
            f"Invalid stage '{cleaned}'. Expected one of: {', '.join(STAGES)}.",
        )

    warning = f"Stage '{cleaned}' normalized to '{canonical}'." if cleaned != canonical else None
    return canonical, warning, None


def validate_csv_iso_date(
    raw: str,
    field_name: str,
    default: str = "",
    auto_convert_dates: bool = False,
) -> tuple[str | None, str | None]:
    """Validate YYYY-MM-DD (or convert DD-MM-YYYY / YYYY/MM/DD when auto_convert_dates=True)."""
    cleaned = (raw or "").strip()
    if not cleaned:
        return default, None
    if auto_convert_dates and not _ISO_DATE_RE.match(cleaned):
        for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%Y/%m/%d"):
            try:
                return datetime.strptime(cleaned, fmt).date().isoformat(), None
            except ValueError:
                continue
    if not _ISO_DATE_RE.match(cleaned):
        return None, f"Invalid {field_name} '{cleaned}': expected ISO date format YYYY-MM-DD."
    try:
        parsed = date.fromisoformat(cleaned)
    except ValueError:
        return None, f"Invalid {field_name} '{cleaned}': not a valid calendar date."
    return parsed.isoformat(), None


def normalize_email_key(email: str | None) -> str:
    return (email or "").strip().casefold()


def normalize_name_company_key(name: str | None, company: str | None) -> tuple[str, str]:
    norm_name = " ".join((name or "").split()).casefold()
    norm_company = " ".join((company or "").split()).casefold()
    return norm_name, norm_company


def classify_followup(
    deal: dict[str, Any],
    today: date | None = None,
) -> dict[str, Any]:
    """Classify a deal's follow-up status using the local server date.

    Returns:
        {
            "status": "overdue" | "due_today" | "upcoming" | "no_follow_up",
            "days_overdue": int (> 0 when overdue, otherwise 0),
            "follow_up_date": str (normalized YYYY-MM-DD, or "" when absent/invalid/closed),
        }
    """
    ref_today = today or date.today()
    stage = str(deal.get("stage") or "").strip()
    if stage in CLOSED_STAGES:
        return {
            "status": "no_follow_up",
            "days_overdue": 0,
            "follow_up_date": "",
        }

    raw_date = deal.get("follow_up_date")
    parsed_date: date | None = None
    if isinstance(raw_date, datetime):
        parsed_date = raw_date.astimezone().date() if raw_date.tzinfo else raw_date.date()
    elif isinstance(raw_date, date):
        parsed_date = raw_date
    elif isinstance(raw_date, str):
        cleaned = raw_date.strip()
        if cleaned:
            try:
                parsed_date = date.fromisoformat(cleaned)
            except ValueError:
                try:
                    dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
                    parsed_date = dt.astimezone().date() if dt.tzinfo else dt.date()
                except (ValueError, TypeError, OverflowError):
                    parsed_date = None

    if parsed_date is None:
        return {
            "status": "no_follow_up",
            "days_overdue": 0,
            "follow_up_date": "",
        }

    delta_days = (ref_today - parsed_date).days
    normalized_date = parsed_date.isoformat()

    if delta_days > 0:
        return {
            "status": "overdue",
            "days_overdue": delta_days,
            "follow_up_date": normalized_date,
        }
    if delta_days == 0:
        return {
            "status": "due_today",
            "days_overdue": 0,
            "follow_up_date": normalized_date,
        }
    return {
        "status": "upcoming",
        "days_overdue": 0,
        "follow_up_date": normalized_date,
    }


_SYSTEM_NOTE_PREFIXES: tuple[str, ...] = (
    "deal created in stage ",
    "stage moved:",
    "imported via csv",
    "synced from project 1a quote",
)
_QUOTE_PREFIX_RE = re.compile(r"^\[QN-\d+\]\s*", re.IGNORECASE)
_JSON_FENCE_RE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.IGNORECASE | re.DOTALL)


def _filter_customer_note(note: Any) -> str:
    """Exclude internal/system activity notes before passing context to Gemini."""
    if not isinstance(note, str):
        return ""
    cleaned = _QUOTE_PREFIX_RE.sub("", note.strip()).strip()
    if not cleaned:
        return ""
    lowered = cleaned.lower()
    if any(lowered.startswith(prefix) for prefix in _SYSTEM_NOTE_PREFIXES):
        return ""
    return cleaned


def _strip_json_fences(text: str) -> str:
    """Strip surrounding markdown JSON code fences if present."""
    match = _JSON_FENCE_RE.match(text)
    return match.group(1).strip() if match else text.strip()


def _parse_gemini_draft(payload: Any) -> tuple[str, str] | None:
    """Safely validate Gemini JSON response and extract (subject, body)."""
    if not isinstance(payload, dict):
        logger.warning("Gemini response payload is not a JSON object")
        return None

    candidates = payload.get("candidates")
    if not isinstance(candidates, list) or not candidates or not isinstance(candidates[0], dict):
        logger.warning("Gemini response missing valid candidates list")
        return None

    content = candidates[0].get("content")
    if not isinstance(content, dict):
        logger.warning("Gemini response missing valid content object")
        return None

    parts = content.get("parts")
    if not isinstance(parts, list) or not parts or not isinstance(parts[0], dict):
        logger.warning("Gemini response missing valid parts list")
        return None

    raw_text = parts[0].get("text")
    if not isinstance(raw_text, str) or not raw_text.strip():
        logger.warning("Gemini response text is missing or not a string")
        return None

    try:
        parsed = json.loads(_strip_json_fences(raw_text))
    except json.JSONDecodeError as exc:
        logger.warning("Gemini response text is not valid JSON: %s", exc.msg)
        return None

    if not isinstance(parsed, dict):
        logger.warning("Gemini parsed JSON is not an object")
        return None

    subject = parsed.get("subject")
    body = parsed.get("body")
    if not isinstance(subject, str) or not isinstance(body, str):
        logger.warning("Gemini draft subject/body must be strings")
        return None

    if "\r" in subject or "\n" in subject:
        logger.warning("Gemini draft subject rejected due to CR/LF characters")
        return None

    subject_clean = subject.strip()
    body_clean = body.strip()
    if not subject_clean or not body_clean:
        logger.warning("Gemini draft subject or body is empty after stripping")
        return None

    return subject_clean, body_clean


def generate_followup_draft(deal: dict[str, Any], template_type: str = "auto") -> dict[str, str]:
    """Lightweight follow-up draft generator personalized from deal context."""
    raw_name = str(deal.get("name") or "").strip()
    name_parts = raw_name.split()
    first_name = name_parts[0] if name_parts else "there"
    company = deal.get("company") or "your team"
    service = deal.get("service_name") or "your project"
    stage = deal.get("stage") or "New"
    value = float(deal.get("deal_value") or 0)
    last_note = deal.get("latest_note") or ""

    if template_type == "auto":
        if stage == "New":
            template_type = "intro"
        elif stage in ("Contacted", "Proposal Sent"):
            template_type = "proposal_followup"
        elif stage == "Negotiation":
            template_type = "closing"
        else:
            template_type = "checkin"

    note_line = f"Following up on our last note ({last_note}), " if last_note else ""

    if template_type == "intro":
        subject = f"Quick intro: {service} for {company}"
        body = (
            f"Hi {first_name},\n\n"
            f"Thanks for connecting with Qwerty Nova! {note_line}"
            f"I'd love to learn more about {company}'s goals for {service} and share a quick scope estimate "
            f"(typically around INR {value:,.0f}).\n\n"
            f"Are you available for a 15-minute call this week?\n\n"
            f"Best regards,\nTeam Qwerty Nova"
        )
    elif template_type == "proposal_followup":
        subject = f"Following up on {company}'s {service} proposal"
        body = (
            f"Hi {first_name},\n\n"
            f"Hope your week is going well. {note_line}"
            f"I wanted to check if you had any questions on the {service} proposal (INR {value:,.0f}) for {company}.\n\n"
            f"Happy to walk through timelines or adjust scope if needed.\n\n"
            f"Best regards,\nTeam Qwerty Nova"
        )
    elif template_type == "closing":
        subject = f"Next steps to kick off {service} for {company}"
        opening = f"{note_line}we" if note_line else "We"
        body = (
            f"Hi {first_name},\n\n"
            f"{opening} have the delivery team ready to start on {company}'s {service} engagement "
            f"(INR {value:,.0f}). Let me know once you're ready to finalize the kickoff date.\n\n"
            f"Best regards,\nTeam Qwerty Nova"
        )
    else:
        subject = f"Checking in from Qwerty Nova — {company}"
        body = (
            f"Hi {first_name},\n\n"
            f"Just checking in to see how things are progressing at {company} regarding {service}. "
            f"Let us know whenever you'd like to reconnect.\n\n"
            f"Best regards,\nTeam Qwerty Nova"
        )

    return {"template_type": template_type, "subject": subject, "body": body}


def generate_ai_followup_draft(deal: dict[str, Any], template_type: str = "auto") -> dict[str, str]:
    """Use Gemini API when GEMINI_API_KEY is configured; otherwise fall back to templates."""
    fallback = generate_followup_draft(deal, template_type)
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return {**fallback, "mode": "template"}

    filtered_note = _filter_customer_note(deal.get("latest_note"))
    context = {
        "name": deal.get("name"),
        "company": deal.get("company"),
        "service": deal.get("service_name"),
        "stage": deal.get("stage"),
        "deal_value_inr": deal.get("deal_value"),
        "latest_note": filtered_note,
        "template_type": fallback["template_type"],
    }
    prompt = (
        "Write a concise, friendly B2B sales follow-up email for Qwerty Nova. "
        'Return strict JSON: {"subject": "...", "body": "..."}. '
        f"Deal context: {json.dumps(context)}"
    )
    try:
        res = httpx.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent",
            headers={"x-goog-api-key": api_key},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4},
            },
            timeout=8.0,
        )
        res.raise_for_status()
        parsed = _parse_gemini_draft(res.json())
        if parsed is not None:
            subject, body = parsed
            return {
                "template_type": fallback["template_type"],
                "subject": subject,
                "body": body,
                "mode": "gemini-ai",
            }
    except httpx.HTTPStatusError as exc:
        logger.warning(
            "Gemini API returned HTTP %s; falling back to template draft",
            exc.response.status_code,
        )
    except Exception as exc:
        message = str(exc).replace(api_key, "[REDACTED]")
        logger.warning(
            "Gemini follow-up draft failed (%s): %s; falling back to template draft",
            type(exc).__name__,
            message,
        )
    return {**fallback, "mode": "template"}
