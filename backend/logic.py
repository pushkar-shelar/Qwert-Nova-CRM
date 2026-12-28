"""Core CRM business rules from Project 2A Brief: stages, scoring, forecast math, and drafts."""

from __future__ import annotations

from datetime import date, datetime
import json
import os
from typing import Any

import httpx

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

        source = (deal.get("source") or "Unknown").strip() or "Unknown"
        if source not in by_source:
            by_source[source] = {
                "source": source,
                "total_deals": 0,
                "won_deals": 0,
                "lost_deals": 0,
                "open_deals": 0,
                "won_revenue": 0.0,
                "conversion_rate": 0.0,
            }
        src = by_source[source]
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
        src["conversion_rate"] = round((src["won_deals"] / total) * 100, 1) if total else 0.0

    return {
        "total_deals": len(deals),
        "open_pipeline_value": round(open_pipeline_total, 2),
        "weighted_pipeline_value": round(weighted_pipeline_total, 2),
        "closed_won_revenue": round(won_revenue_total, 2),
        "closed_lost_value": round(lost_revenue_total, 2),
        "by_stage": list(by_stage.values()),
        "by_source": sorted(by_source.values(), key=lambda x: x["total_deals"], reverse=True),
    }


def generate_followup_draft(deal: dict[str, Any], template_type: str = "auto") -> dict[str, str]:
    """Lightweight follow-up draft generator personalized from deal context."""
    name = deal.get("name") or "there"
    first_name = name.split()[0]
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
        body = (
            f"Hi {first_name},\n\n"
            f"{note_line}we have the delivery team ready to start on {company}'s {service} engagement "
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

    prompt = (
        "Write a concise, friendly B2B sales follow-up email for Qwerty Nova. "
        'Return strict JSON: {"subject": "...", "body": "..."}. '
        f"Deal context: {json.dumps({'name': deal.get('name'), 'company': deal.get('company'), 'service': deal.get('service_name'), 'stage': deal.get('stage'), 'deal_value_inr': deal.get('deal_value'), 'latest_note': deal.get('latest_note'), 'template_type': fallback['template_type']})}"
    )
    try:
        res = httpx.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent",
            params={"key": api_key},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4},
            },
            timeout=8.0,
        )
        res.raise_for_status()
        text = res.json()["candidates"][0]["content"]["parts"][0]["text"]
        parsed = json.loads(text)
        if parsed.get("subject") and parsed.get("body"):
            return {
                "template_type": fallback["template_type"],
                "subject": str(parsed["subject"]),
                "body": str(parsed["body"]),
                "mode": "gemini-ai",
            }
    except Exception:
        pass
    return {**fallback, "mode": "template"}
