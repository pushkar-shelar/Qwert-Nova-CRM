# Qwerty Nova SMB CRM — API Reference (Project 2A)

Interactive OpenAPI/Swagger documentation is also served locally at `http://127.0.0.1:8000/docs` when running the FastAPI app.

This reference documents the five Member 3 API endpoints verified against [backend/main.py](../backend/main.py), [backend/logic.py](../backend/logic.py), and [backend/db.py](../backend/db.py).

---

## Authentication & API Keys

- **Admin-only cookie authentication:** All CRM endpoints (`/api/meta`, `/api/deals*`, `/api/pipeline/summary`, `/api/follow-ups`, `/api/leads/*`, `/api/sync-quotes`) require a valid HMAC-SHA256 signed HTTP-only admin cookie (`qn_crm_admin`), returning `401` when unauthenticated.
  - `GET /api/admin/config` — returns `{ "googleClientId": "..." }`.
  - `GET /api/admin/session` — returns current admin session state (`authenticated`, `role`, `email`, `name`, `username`).
  - `POST /api/admin/login` — authenticates via `identifier` + `password` (against `.env` or Supabase `portal_users` with `role='admin'`); returns `403` for non-admin accounts and `429` after 10 failed attempts in 15 minutes.
  - `POST /api/admin/google` — verifies Google ID token and restricts access to admin emails/`portal_users` (`403` otherwise).
  - `POST /api/admin/logout` — clears the `qn_crm_admin` cookie.
- **Health check:** `GET /api/health` (add `?check_db=1` for a live `SELECT 1` DB probe).
- **Filtering & Pagination:** `GET /api/deals` supports optional `?stage=...&source=...&q=...&limit=...&offset=...`.
- **CSV Import Options:** `POST /api/leads/import` supports optional form fields `default_service`, `on_duplicate` (`skip` | `update`), and `auto_convert_dates` (`false` | `true` for `DD-MM-YYYY`).
- **Server-side Gemini API key:** `GEMINI_API_KEY` is read exclusively from the server environment. Clients never send an API key header.
- **Database mode:** When `DATABASE_URL` is set, endpoints use Supabase Postgres (debounced `sync_1a_quotes_pg()` pulls new & updated `quote_requests`, and CRM stage updates push back to `quote_requests`). Without `DATABASE_URL`, local SQLite (`data/crm.sqlite3` or `CRM_DB_PATH`) is used.

---

## 1. `GET /api/follow-ups`

Returns open deals with valid scheduled follow-up dates, classified and sorted by urgency.

### Request
- **Method:** `GET`
- **Parameters:** None
- **Side effect (Postgres only):** Syncs new Project 1A quotes (`quote_requests` if present, otherwise `quotes`) before querying.

### Classification Rules
Handled by `classify_followup()` in `backend/logic.py` using the **local server date** (`date.today()`):
- Deals in `Closed-Won` or `Closed-Lost` are excluded.
- Deals with blank or unparseable `follow_up_date` values are excluded.
- ISO date strings (`YYYY-MM-DD`) and ISO timestamps (converted to local timezone if timezone-aware) are parsed; `follow_up_date` in the response is normalized to `YYYY-MM-DD`.
- Status calculation (`delta_days = (today - follow_up_date).days`):
  - `delta_days > 0` → `"overdue"` (`days_overdue = delta_days`)
  - `delta_days == 0` → `"due_today"` (`days_overdue = 0`)
  - `delta_days < 0` → `"upcoming"` (`days_overdue = 0`)

### Sorting Rules
Results are sorted ascending by:
1. Status priority: `"overdue"` (`0`), `"due_today"` (`1`), `"upcoming"` (`2`)
2. `follow_up_date` (earliest first)
3. `deal_id` (lowest first)

### Response (`200 OK`)
JSON array of objects (empty array `[]` if none qualify). Note that the ID field is named `deal_id` (not `id`).

```json
[
  {
    "deal_id": 5,
    "name": "Vikram Desai",
    "company": "Bloom Studio",
    "email": "vikram@bloom.example",
    "phone": "+91-98201-11005",
    "stage": "New",
    "follow_up_date": "2026-12-28",
    "status": "overdue",
    "days_overdue": 1
  },
  {
    "deal_id": 4,
    "name": "Sneha Iyer",
    "company": "NovaFin Advisory",
    "email": "sneha@novafin.example",
    "phone": "+91-98201-11004",
    "stage": "Contacted",
    "follow_up_date": "2026-12-29",
    "status": "due_today",
    "days_overdue": 0
  }
]
```

### Errors
No custom HTTP error responses are raised by this endpoint.

---

## 2. `POST /api/deals/{deal_id}/draft-followup`

Generates a personalized follow-up email draft (`subject` and `body`) for a deal using Gemini AI when `GEMINI_API_KEY` is configured, with automatic fallback to deterministic templates.

### Request
- **Method:** `POST`
- **Path parameter:** `deal_id` (`integer`, required)
- **Content-Type:** `application/json`
- **Body (`DraftRequest`):**

```json
{
  "template_type": "auto"
}
```

| Field | Type | Default | Allowed Values |
| --- | --- | --- | --- |
| `template_type` | `string` | `"auto"` | `"auto"`, `"intro"`, `"proposal_followup"`, `"closing"`, `"checkin"` |

When `template_type` is `"auto"`, it resolves based on the deal's `stage`:
- `"New"` → `"intro"`
- `"Contacted"` or `"Proposal Sent"` → `"proposal_followup"`
- `"Negotiation"` → `"closing"`
- `"Closed-Won"` or `"Closed-Lost"` (or any other value) → `"checkin"`

### Gemini AI Configuration & Fallback Behaviour
Handled by `generate_ai_followup_draft()` in `backend/logic.py`:
- **Model endpoint:** `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent`
- **Auth header:** `x-goog-api-key: <GEMINI_API_KEY>` (never sent in query params)
- **Generation config:** `responseMimeType: "application/json"`, `temperature: 0.4`
- **Timeout:** `8.0` seconds
- **System-note filtering:** Before building the Gemini prompt, `_filter_customer_note()` strips a leading `[QN-<digits>] ` prefix and excludes system-generated notes starting with `"deal created in stage "`, `"stage moved:"`, `"imported via csv"`, or `"synced from project 1a quote"`. *(Note: the deterministic template fallback `generate_followup_draft()` does **not** filter `latest_note`.)*
- **Fallback trigger:** Returns `mode: "template"` whenever `GEMINI_API_KEY` is missing/blank, Gemini returns an HTTP error, the request times out or fails, the JSON response lacks valid `candidates[0].content.parts[0].text`, parsed JSON is invalid/non-object, `subject` or `body` is missing/non-string/blank, or `subject` contains `\r` or `\n`.

### Response (`200 OK`)
| Field | Type | Description |
| --- | --- | --- |
| `template_type` | `string` | Resolved template type (never `"auto"`) |
| `subject` | `string` | Email subject line |
| `body` | `string` | Email body text |
| `mode` | `string` | `"gemini-ai"` or `"template"` |

Example (deterministic template response for a `Proposal Sent` deal):

```json
{
  "template_type": "proposal_followup",
  "subject": "Following up on Verve Retail's AI chatbot proposal",
  "body": "Hi Aarav,\n\nHope your week is going well. Following up on our last note (Sent WhatsApp + OpenAI chatbot scope), I wanted to check if you had any questions on the AI chatbot proposal (INR 135,000) for Verve Retail.\n\nHappy to walk through timelines or adjust scope if needed.\n\nBest regards,\nTeam Qwerty Nova",
  "mode": "template"
}
```

### Error Responses
- **`404 Not Found`:** `{"detail": "Deal not found"}` when no deal matches `deal_id`.
- **`422 Unprocessable Entity`:** FastAPI validation error when `deal_id` is not an integer or `template_type` is not one of the allowed literals.

---

## 3. `GET /api/pipeline/summary`

Computes overall pipeline KPIs, per-stage totals, and per-source conversion analytics across all CRM deals.

### Request
- **Method:** `GET`
- **Parameters:** None
- **Side effect (Postgres only):** Syncs new Project 1A quotes before querying.

### Calculations & Grouping Rules
Handled by `compute_pipeline_summary()` in `backend/logic.py`:
- **Stage win probabilities:** `New`: `0.10`, `Contacted`: `0.25`, `Proposal Sent`: `0.50`, `Negotiation`: `0.75`, `Closed-Won`: `1.00`, `Closed-Lost`: `0.00`.
- **Open pipeline:** `open_pipeline_value` sums `deal_value` for all deals not in `Closed-Won` or `Closed-Lost`.
- **Weighted pipeline:** `weighted_pipeline_value` sums `deal_value * probability` for open deals only.
- **Closed totals:** `closed_won_revenue` and `closed_lost_value` are reported separately from open/weighted pipeline values.
- **`by_stage`:** Always returns all 6 stages in pipeline order (`New` → `Closed-Lost`). Top-level totals and `by_source[].won_revenue` are rounded to 2 decimal places; `by_stage[].raw_value` and `by_stage[].weighted_value` are unrounded floats.
- **`by_source`:**
  - Blank, whitespace-only, or null `source` values are grouped as `"Unknown"`.
  - Grouping is case-insensitive (`source.casefold()`); the first encountered casing is preserved as the display `source`.
  - `conversion_rate = round((won_deals / total_deals) * 100, 1)` (or `0.0` if `total_deals == 0`).
  - Sorted by `total_deals` descending, then `won_revenue` descending, then `source` ascending (case-insensitive).

### Response (`200 OK`)

```json
{
  "total_deals": 8,
  "open_pipeline_value": 740000.0,
  "weighted_pipeline_value": 350750.0,
  "closed_won_revenue": 225000.0,
  "closed_lost_value": 65000.0,
  "by_stage": [
    {
      "stage": "New",
      "probability": 0.1,
      "count": 1,
      "raw_value": 70000.0,
      "weighted_value": 7000.0
    },
    {
      "stage": "Contacted",
      "probability": 0.25,
      "count": 1,
      "raw_value": 250000.0,
      "weighted_value": 62500.0
    },
    {
      "stage": "Proposal Sent",
      "probability": 0.5,
      "count": 1,
      "raw_value": 135000.0,
      "weighted_value": 67500.0
    },
    {
      "stage": "Negotiation",
      "probability": 0.75,
      "count": 2,
      "raw_value": 285000.0,
      "weighted_value": 213750.0
    },
    {
      "stage": "Closed-Won",
      "probability": 1.0,
      "count": 2,
      "raw_value": 225000.0,
      "weighted_value": 225000.0
    },
    {
      "stage": "Closed-Lost",
      "probability": 0.0,
      "count": 1,
      "raw_value": 65000.0,
      "weighted_value": 0.0
    }
  ],
  "by_source": [
    {
      "source": "Referral",
      "total_deals": 2,
      "won_deals": 2,
      "lost_deals": 0,
      "open_deals": 0,
      "won_revenue": 225000.0,
      "conversion_rate": 100.0
    },
    {
      "source": "Cold Outreach",
      "total_deals": 2,
      "won_deals": 0,
      "lost_deals": 1,
      "open_deals": 1,
      "won_revenue": 0.0,
      "conversion_rate": 0.0
    },
    {
      "source": "Quote Portal",
      "total_deals": 2,
      "won_deals": 0,
      "lost_deals": 0,
      "open_deals": 2,
      "won_revenue": 0.0,
      "conversion_rate": 0.0
    },
    {
      "source": "LinkedIn",
      "total_deals": 1,
      "won_deals": 0,
      "lost_deals": 0,
      "open_deals": 1,
      "won_revenue": 0.0,
      "conversion_rate": 0.0
    },
    {
      "source": "Website",
      "total_deals": 1,
      "won_deals": 0,
      "lost_deals": 0,
      "open_deals": 1,
      "won_revenue": 0.0,
      "conversion_rate": 0.0
    }
  ]
}
```

### Errors
No custom HTTP error responses are raised by this endpoint.

---

## 4. `POST /api/leads/import`

Imports leads from an uploaded CSV file into `crm_deals`, logging an `"Imported via CSV"` note in `crm_activities` for each inserted deal.

### Request
- **Method:** `POST`
- **Content-Type:** `multipart/form-data`
- **Required field:** `file` (CSV file)
- **Encoding:** Decoded as `utf-8-sig` (automatically strips UTF-8 BOM `\ufeff`) with `errors="replace"`.

```bash
curl -X POST http://127.0.0.1:8000/api/leads/import \
  -F "file=@data/sample_leads_full.csv"
```

### Header Normalization & Aliases
Handled by `normalize_csv_header()` in `backend/logic.py`:
1. Strip leading UTF-8 BOM and surrounding whitespace.
2. Convert to lowercase.
3. Replace runs of whitespace and hyphens (`[\s\-]+`) with a single underscore (`_`).
4. Collapse repeated underscores and trim leading/trailing underscores.
5. Map known aliases to canonical field names:

| Canonical Field | Accepted Aliases (after normalization) |
| --- | --- |
| `name` *(required)* | `contact_name`, `full_name`, `lead_name` |
| `company` *(required)* | `company_name`, `organization`, `organisation` |
| `email` | `email_address` |
| `phone` | `phone_number`, `mobile` |
| `source` | `lead_source` |
| `service_name` | `service` |
| `deal_value` | `value`, `amount`, `deal_amount`, `deal_size`, `price`, `budget` |
| `stage` | `pipeline_stage`, `status` |
| `last_contact_date` | `last_contact`, `last_contacted`, `last_contacted_date` |
| `follow_up_date` | `follow_up`, `followup_date`, `followup`, `next_follow_up`, `next_follow_up_date` |

If multiple columns map to the same canonical field, a row-1 warning is appended and the **first non-empty value** per row is used. Completely blank data rows are ignored (neither imported nor counted as skipped).

### Columns, Defaults & Validation
| Field | Required | Default When Blank | Validation Rules |
| --- | --- | --- | --- |
| `name` | **Yes** | — | Non-empty after trimming; blank triggers row error and skips row. |
| `company` | **Yes** | — | Non-empty after trimming; blank triggers row error and skips row. |
| `email` | No | `""` | Used for duplicate detection when non-empty (trimmed + case-folded). |
| `phone` | No | `""` | Stored as trimmed string. |
| `source` | No | `"CSV Import"` | Stored as trimmed string. |
| `service_name` | No | `"Business website"` | Stored as trimmed string. |
| `deal_value` | No | `0.0` | Accepts plain decimals/integers and optional currency prefix (`₹`, `INR`, `Rs.`) with valid Western (`120,000`) or Indian (`1,20,000`) comma grouping. Rejects negative numbers, malformed commas/signs, non-numeric strings, and non-finite values (`NaN`, `inf`, `-inf`, `Infinity`, overflow). Invalid values are **never** silently converted to `0`. |
| `stage` | No | `"New"` | Must match one of the 6 stages: `New`, `Contacted`, `Proposal Sent`, `Negotiation`, `Closed-Won`, `Closed-Lost` (case-insensitive match is normalized to canonical casing with a non-blocking warning). Unknown values skip the row with an error. |
| `last_contact_date` | No | Current **UTC** date (`now_iso()[:10]`) | Must strictly match `YYYY-MM-DD` and be a valid calendar date. |
| `follow_up_date` | No | `""` | When non-blank, must strictly match `YYYY-MM-DD` and be a valid calendar date. If supplied for a closed deal (`Closed-Won` / `Closed-Lost`), the row is imported with a warning that follow-up reminders ignore it. |

### Duplicate Handling
Duplicates are checked after row validation (both against existing `crm_deals` records and earlier rows inserted during the same upload):
1. **Email match** (when `email` is non-empty): `email.strip().casefold()`.
2. **Name + company match:** `(" ".join(name.split()).casefold(), " ".join(company.split()).casefold())`.

Duplicate rows are **not** inserted; they increment `skipped` and append an entry to `warnings`.

### Response (`200 OK`)
`imported` and `skipped` are always present; `errors` and `warnings` are always arrays of `{row, field, message}` objects (`row` is 1-based, where row `1` is the header and data rows start at `2`).

- **`errors`:** Validation failures that caused a row to be skipped (missing `name`/`company`, invalid/negative/non-finite `deal_value`, unknown `stage`, invalid `last_contact_date`/`follow_up_date`).
- **`warnings`:** Skipped duplicate rows **and** non-blocking notices (duplicate header aliases, stage case normalization, `follow_up_date` on closed deals).

```json
{
  "imported": 1,
  "skipped": 2,
  "errors": [
    {
      "row": 3,
      "field": "deal_value",
      "message": "Invalid deal_value '-5000': negative values are not allowed."
    }
  ],
  "warnings": [
    {
      "row": 4,
      "field": "email",
      "message": "Skipped duplicate lead with existing email 'neha@apex.example'."
    }
  ]
}
```

### Error Responses
- **`400 Bad Request`:**
  - `{"detail": "CSV file is empty or missing a header row."}`
  - `{"detail": "Invalid CSV file format: <csv error>"}`
  - `{"detail": "CSV is missing required column(s): name, company."}` *(lists only the missing columns)*
- **`422 Unprocessable Entity`:** FastAPI validation error if the multipart `file` field is missing.

---

## 5. `GET /api/leads/export`

Exports all deals from `crm_deals` as a downloadable CSV compatible with `POST /api/leads/import`.

### Request
- **Method:** `GET`
- **Parameters:** None

### Response (`200 OK`)
- **Content-Type:** `text/csv`
- **Header:** `Content-Disposition: attachment; filename=qwerty_nova_leads.csv`
- **Row ordering:** `ORDER BY id ASC`
- **Exact 10-column header order:**
  1. `name`
  2. `company`
  3. `email`
  4. `phone`
  5. `source`
  6. `deal value`
  7. `stage`
  8. `last contact date`
  9. `service_name`
  10. `follow_up_date`

Example output:

```csv
name,company,email,phone,source,deal value,stage,last contact date,service_name,follow_up_date
Neha Verma,Apex Manufacturing,neha@apexmfg.example,+91-98111-22001,Website,120000.0,New,2026-12-27,AI chatbot,2026-12-31
```

Re-importing an exported CSV into an empty database preserves `service_name` and `follow_up_date` without data loss. Re-importing into the same database skips existing rows as duplicates.

### Errors
No custom HTTP error responses are raised by this endpoint.
