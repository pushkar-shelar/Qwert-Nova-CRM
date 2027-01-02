"""Automated tests for Qwerty Nova SMB CRM (including the Friday Demo flow)."""

import csv
import io
import json
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
from fastapi.testclient import TestClient

from backend.logic import (
    compute_pipeline_summary,
    generate_ai_followup_draft,
    generate_followup_draft,
    normalize_csv_header,
    parse_csv_deal_value,
    sanitize_csv_cell,
    unescape_csv_formula_prefix,
    validate_csv_iso_date,
    validate_csv_stage,
)


class TestCrmApi(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        os.environ["DATABASE_URL"] = ""
        os.environ["QN_SEED_DEMO"] = "1"
        os.environ["CRM_DB_PATH"] = str(Path(self.tmp_dir.name) / "test_crm.sqlite3")

        from backend.main import app

        self.client_ctx = TestClient(app)
        self.client = self.client_ctx.__enter__()
        self.client.post(
            "/api/admin/login",
            json={"identifier": os.getenv("QN_ADMIN_USER", "admin"), "password": os.getenv("QN_ADMIN_PASSWORD", "demo-change-me")},
        )
        login_res = self.client.post(
            "/api/admin/login",
            json={"identifier": os.getenv("QN_ADMIN_USER", "admin"), "password": os.getenv("QN_ADMIN_PASSWORD", "demo-change-me")},
        )
        self.assertEqual(login_res.status_code, 200)

    def tearDown(self) -> None:
        self.client_ctx.__exit__(None, None, None)
        self.tmp_dir.cleanup()

    def test_seed_and_summary(self) -> None:
        self.client.post(
            "/api/deals",
            json={
                "name": "Test Contact",
                "company": "Test Co",
                "deal_value": 100000,
                "stage": "Proposal Sent",
            },
        )
        deals = self.client.get("/api/deals").json()
        self.assertEqual(len(deals), 1)

        summary = self.client.get("/api/pipeline/summary").json()
        self.assertEqual(summary["weighted_pipeline_value"], 50000.0)
        self.assertEqual(summary["closed_won_revenue"], 0.0)

    def test_friday_demo_flow_csv_to_closed_won(self) -> None:
        before = self.client.get("/api/pipeline/summary").json()

        csv_content = (
            "name,company,email,phone,source,deal value,stage,last contact date\n"
            "Test Lead,Demo Corp,demo@corp.example,99999,Referral,100000,Proposal Sent,2026-12-28\n"
        )
        imp = self.client.post(
            "/api/leads/import",
            files={"file": ("leads.csv", csv_content.encode("utf-8"), "text/csv")},
        )
        self.assertEqual(imp.status_code, 200)
        self.assertEqual(imp.json()["imported"], 1)

        deals = self.client.get("/api/deals").json()
        demo_deal = next(d for d in deals if d["company"] == "Demo Corp")

        # Weighted pipeline should increase by 50% of 100,000 = 50,000
        mid = self.client.get("/api/pipeline/summary").json()
        self.assertAlmostEqual(mid["weighted_pipeline_value"], before["weighted_pipeline_value"] + 50000)

        # Move to Closed-Won
        upd = self.client.patch(f"/api/deals/{demo_deal['id']}", json={"stage": "Closed-Won"})
        self.assertEqual(upd.status_code, 200)

        after = self.client.get("/api/pipeline/summary").json()
        self.assertAlmostEqual(after["closed_won_revenue"], before["closed_won_revenue"] + 100000)
        self.assertAlmostEqual(after["weighted_pipeline_value"], before["weighted_pipeline_value"])

    def test_production_security_headers_and_csv_safety(self) -> None:
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(health.headers.get("x-frame-options"), "DENY")
        self.assertEqual(health.headers.get("cache-control"), "no-store")

        empty_csv = self.client.post(
            "/api/leads/import",
            files={"file": ("empty.csv", b"", "text/csv")},
        )
        self.assertEqual(empty_csv.status_code, 400)

        self.client.post(
            "/api/deals",
            json={"name": "=CMD()", "company": "Safe Co", "deal_value": 50000},
        )
        exported = self.client.get("/api/leads/export")
        self.assertEqual(exported.status_code, 200)
        self.assertIn("'=CMD()", exported.text)

    def test_activity_log_and_followup_draft(self) -> None:
        created = self.client.post(
            "/api/deals",
            json={
                "name": "Neha",
                "company": "Acme Corp",
                "deal_value": 80000,
                "stage": "Contacted",
            },
        ).json()
        target = created

        act = self.client.post(
            f"/api/deals/{target['id']}/activities",
            json={"activity_type": "call", "note": "Discussed timeline"},
        )
        self.assertEqual(act.status_code, 201)
        self.assertEqual(act.json()["activities"][0]["note"], "Discussed timeline")

        draft = self.client.post(
            f"/api/deals/{target['id']}/draft-followup",
            json={"template_type": "auto"},
        )
        self.assertEqual(draft.status_code, 200)
        self.assertIn(target["company"], draft.json()["body"])


class TestAiFollowupDraft(unittest.TestCase):
    """Unit tests for Gemini AI follow-up draft generation with mocked HTTP calls."""

    def setUp(self) -> None:
        self.fake_key = "test-placeholder-key-not-real"
        self.base_deal = {
            "name": "Priya Nair",
            "company": "Kinetix Logistics",
            "service_name": "Workflow automation",
            "stage": "Proposal Sent",
            "deal_value": 105000,
            "latest_note": "Requested milestone breakdown for ERP sync",
        }
        self._env_patch = patch.dict(os.environ, {"GEMINI_API_KEY": self.fake_key}, clear=False)
        self._env_patch.start()
        self.addCleanup(self._env_patch.stop)

    @staticmethod
    def _mock_response(payload: dict) -> MagicMock:
        response = MagicMock()
        response.raise_for_status.return_value = None
        response.json.return_value = payload
        return response

    @classmethod
    def _gemini_text_response(cls, text: str) -> MagicMock:
        return cls._mock_response(
            {"candidates": [{"content": {"parts": [{"text": text}]}}]}
        )

    @staticmethod
    def _extract_prompt_context(mock_post: MagicMock) -> dict:
        sent_json = mock_post.call_args.kwargs["json"]
        prompt_text = sent_json["contents"][0]["parts"][0]["text"]
        marker = "Deal context: "
        _, context_json = prompt_text.split(marker, 1)
        return json.loads(context_json)

    def _expected_fallback(self, deal: dict | None = None, template_type: str = "auto") -> dict:
        target = self.base_deal if deal is None else deal
        return {**generate_followup_draft(target, template_type), "mode": "template"}

    def test_valid_gemini_response_returns_ai_mode(self) -> None:
        ai_payload = json.dumps(
            {
                "subject": "ERP sync proposal follow-up for Kinetix Logistics",
                "body": "Hi Priya,\n\nSharing a quick check-in on the milestone breakdown.\n\nBest,\nQwerty Nova",
            }
        )
        with patch("backend.logic.httpx.post", return_value=self._gemini_text_response(ai_payload)):
            result = generate_ai_followup_draft(self.base_deal, template_type="auto")

        self.assertEqual(
            result,
            {
                "template_type": "proposal_followup",
                "subject": "ERP sync proposal follow-up for Kinetix Logistics",
                "body": "Hi Priya,\n\nSharing a quick check-in on the milestone breakdown.\n\nBest,\nQwerty Nova",
                "mode": "gemini-ai",
            },
        )

    def test_markdown_fenced_json_response_is_parsed(self) -> None:
        fenced_text = (
            "```json\n"
            '{"subject": "Quick follow-up", "body": "Hi Priya, happy to review timelines."}\n'
            "```"
        )
        with patch("backend.logic.httpx.post", return_value=self._gemini_text_response(fenced_text)):
            result = generate_ai_followup_draft(self.base_deal)

        self.assertEqual(result["mode"], "gemini-ai")
        self.assertEqual(result["subject"], "Quick follow-up")
        self.assertEqual(result["body"], "Hi Priya, happy to review timelines.")

    def test_missing_or_empty_candidates_falls_back_to_template(self) -> None:
        expected = self._expected_fallback()
        for payload in ({}, {"candidates": []}, {"candidates": [{}]}):
            with self.subTest(payload=payload):
                with patch("backend.logic.httpx.post", return_value=self._mock_response(payload)):
                    result = generate_ai_followup_draft(self.base_deal)
                self.assertEqual(result, expected)

    def test_invalid_json_falls_back_to_template(self) -> None:
        expected = self._expected_fallback()
        with patch(
            "backend.logic.httpx.post",
            return_value=self._gemini_text_response("not valid json {["),
        ):
            result = generate_ai_followup_draft(self.base_deal)

        self.assertEqual(result, expected)

    def test_empty_subject_or_body_falls_back_to_template(self) -> None:
        expected = self._expected_fallback()
        cases = [
            {"subject": "", "body": "Valid body"},
            {"subject": "   ", "body": "Valid body"},
            {"subject": "Valid subject", "body": ""},
            {"subject": "Valid subject", "body": "   \n  "},
        ]
        for draft in cases:
            with self.subTest(draft=draft):
                with patch(
                    "backend.logic.httpx.post",
                    return_value=self._gemini_text_response(json.dumps(draft)),
                ):
                    result = generate_ai_followup_draft(self.base_deal)
                self.assertEqual(result, expected)

    def test_subject_with_cr_or_lf_falls_back_to_template(self) -> None:
        expected = self._expected_fallback()
        for bad_subject in ("Line1\rLine2", "Line1\nBcc: evil@example.com", "Line1\r\nLine2"):
            with self.subTest(subject=bad_subject):
                payload = json.dumps({"subject": bad_subject, "body": "Valid body"})
                with patch(
                    "backend.logic.httpx.post",
                    return_value=self._gemini_text_response(payload),
                ):
                    result = generate_ai_followup_draft(self.base_deal)
                self.assertEqual(result, expected)

    def test_missing_api_key_falls_back_without_http_request(self) -> None:
        expected = self._expected_fallback()
        for key_value in (None, "", "   "):
            with self.subTest(key_value=key_value):
                with patch.dict(os.environ, {}, clear=False):
                    if key_value is None:
                        os.environ.pop("GEMINI_API_KEY", None)
                    else:
                        os.environ["GEMINI_API_KEY"] = key_value
                    with patch("backend.logic.httpx.post") as mock_post:
                        result = generate_ai_followup_draft(self.base_deal)
                mock_post.assert_not_called()
                self.assertEqual(result, expected)

    def test_network_failure_falls_back_to_template(self) -> None:
        expected = self._expected_fallback()
        for error in (
            httpx.ConnectError("connection refused"),
            httpx.ReadTimeout("request timed out"),
        ):
            with self.subTest(error=type(error).__name__):
                with patch("backend.logic.httpx.post", side_effect=error):
                    result = generate_ai_followup_draft(self.base_deal)
                self.assertEqual(result, expected)

    def test_api_key_sent_in_header_not_query_params(self) -> None:
        ai_payload = json.dumps({"subject": "Hello", "body": "Following up."})
        with patch(
            "backend.logic.httpx.post",
            return_value=self._gemini_text_response(ai_payload),
        ) as mock_post:
            generate_ai_followup_draft(self.base_deal)

        mock_post.assert_called_once()
        called_url = mock_post.call_args.args[0]
        called_kwargs = mock_post.call_args.kwargs

        self.assertEqual(called_kwargs.get("headers"), {"x-goog-api-key": self.fake_key})
        self.assertNotIn("params", called_kwargs)
        self.assertNotIn(self.fake_key, called_url)

    def test_prompt_excludes_system_notes_and_preserves_customer_notes(self) -> None:
        ai_payload = json.dumps({"subject": "Hello", "body": "Following up."})
        system_notes = [
            "Deal created in stage 'New'",
            "Stage moved: New -> Proposal Sent",
            "Imported via CSV",
            "[QN-42] Synced from Project 1A Quote QN-42",
        ]
        for note in system_notes:
            with self.subTest(system_note=note):
                deal = {**self.base_deal, "latest_note": note}
                with patch(
                    "backend.logic.httpx.post",
                    return_value=self._gemini_text_response(ai_payload),
                ) as mock_post:
                    generate_ai_followup_draft(deal)
                context = self._extract_prompt_context(mock_post)
                self.assertEqual(context["latest_note"], "")

        customer_notes = [
            ("Requested milestone breakdown for ERP sync", "Requested milestone breakdown for ERP sync"),
            ("[QN-42] Wants WhatsApp bot demo next Tuesday", "Wants WhatsApp bot demo next Tuesday"),
        ]
        for raw_note, expected_note in customer_notes:
            with self.subTest(customer_note=raw_note):
                deal = {**self.base_deal, "latest_note": raw_note}
                with patch(
                    "backend.logic.httpx.post",
                    return_value=self._gemini_text_response(ai_payload),
                ) as mock_post:
                    generate_ai_followup_draft(deal)
                context = self._extract_prompt_context(mock_post)
                self.assertEqual(context["latest_note"], expected_note)


class TestSourceConversionAnalytics(unittest.TestCase):
    """Unit and API tests for source conversion analytics."""

    def test_empty_dataset_returns_empty_by_source(self) -> None:
        summary = compute_pipeline_summary([])
        self.assertEqual(summary["total_deals"], 0)
        self.assertEqual(summary["closed_won_revenue"], 0.0)
        self.assertEqual(summary["by_source"], [])

    def test_multiple_sources_mixed_and_zero_conversions(self) -> None:
        deals = [
            {"source": "Referral", "stage": "Closed-Won", "deal_value": 100000.1},
            {"source": "Referral", "stage": "Closed-Won", "deal_value": 50000.2},
            {"source": "Referral", "stage": "Proposal Sent", "deal_value": 80000},
            {"source": "LinkedIn", "stage": "Closed-Lost", "deal_value": 60000},
            {"source": "LinkedIn", "stage": "New", "deal_value": 40000},
            {"source": "Website", "stage": "Closed-Won", "deal_value": 75000},
        ]
        summary = compute_pipeline_summary(deals)
        by_source = {item["source"]: item for item in summary["by_source"]}

        self.assertEqual(
            by_source["Referral"],
            {
                "source": "Referral",
                "total_deals": 3,
                "won_deals": 2,
                "lost_deals": 0,
                "open_deals": 1,
                "won_revenue": 150000.3,
                "conversion_rate": 66.7,
            },
        )
        self.assertEqual(
            by_source["LinkedIn"],
            {
                "source": "LinkedIn",
                "total_deals": 2,
                "won_deals": 0,
                "lost_deals": 1,
                "open_deals": 1,
                "won_revenue": 0.0,
                "conversion_rate": 0.0,
            },
        )
        self.assertEqual(
            by_source["Website"],
            {
                "source": "Website",
                "total_deals": 1,
                "won_deals": 1,
                "lost_deals": 0,
                "open_deals": 0,
                "won_revenue": 75000.0,
                "conversion_rate": 100.0,
            },
        )
        self.assertEqual(
            [item["source"] for item in summary["by_source"]],
            ["Referral", "LinkedIn", "Website"],
        )

    def test_missing_empty_and_whitespace_sources_group_as_unknown(self) -> None:
        deals = [
            {"source": None, "stage": "Closed-Won", "deal_value": 50000},
            {"source": "", "stage": "New", "deal_value": 30000},
            {"source": "   ", "stage": "Closed-Lost", "deal_value": 20000},
        ]
        summary = compute_pipeline_summary(deals)
        self.assertEqual(len(summary["by_source"]), 1)
        self.assertEqual(
            summary["by_source"][0],
            {
                "source": "Unknown",
                "total_deals": 3,
                "won_deals": 1,
                "lost_deals": 1,
                "open_deals": 1,
                "won_revenue": 50000.0,
                "conversion_rate": 33.3,
            },
        )

    def test_case_insensitive_source_grouping(self) -> None:
        deals = [
            {"source": "Website", "stage": "Closed-Won", "deal_value": 100000},
            {"source": "website", "stage": "New", "deal_value": 50000},
            {"source": "  WEBSITE  ", "stage": "Closed-Lost", "deal_value": 40000},
        ]
        summary = compute_pipeline_summary(deals)
        self.assertEqual(len(summary["by_source"]), 1)
        src = summary["by_source"][0]
        self.assertEqual(src["source"], "Website")
        self.assertEqual(src["total_deals"], 3)
        self.assertEqual(src["won_deals"], 1)
        self.assertEqual(src["lost_deals"], 1)
        self.assertEqual(src["open_deals"], 1)
        self.assertEqual(src["won_revenue"], 100000.0)
        self.assertEqual(src["conversion_rate"], 33.3)

    def test_api_pipeline_summary_uses_live_database_records(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            env_updates = {
                "DATABASE_URL": "",
                "QN_SEED_DEMO": "0",
                "CRM_DB_PATH": str(Path(tmp_dir) / "analytics_test.sqlite3"),
            }
            with patch.dict(os.environ, env_updates, clear=False):
                from backend.main import app

                with TestClient(app) as client:
                    client.post(
                        "/api/admin/login",
                        json={"identifier": os.getenv("QN_ADMIN_USER", "admin"), "password": os.getenv("QN_ADMIN_PASSWORD", "demo-change-me")},
                    )
                    empty_res = client.get("/api/pipeline/summary")
                    self.assertEqual(empty_res.status_code, 200)
                    self.assertEqual(empty_res.json()["total_deals"], 0)
                    self.assertEqual(empty_res.json()["by_source"], [])

                    created_deals = [
                        {"name": "A", "company": "Co A", "source": "Referral", "deal_value": 120000, "stage": "Closed-Won"},
                        {"name": "B", "company": "Co B", "source": "referral", "deal_value": 80000, "stage": "Contacted"},
                        {"name": "C", "company": "Co C", "source": "Cold Outreach", "deal_value": 50000, "stage": "Closed-Lost"},
                        # POST /api/deals normalizes blank/whitespace source to "Website"
                        {"name": "D", "company": "Co D", "source": "   ", "deal_value": 60000, "stage": "New"},
                    ]
                    for payload in created_deals:
                        res = client.post("/api/deals", json=payload)
                        self.assertEqual(res.status_code, 201)

                    summary_res = client.get("/api/pipeline/summary")
                    self.assertEqual(summary_res.status_code, 200)
                    by_source = {item["source"]: item for item in summary_res.json()["by_source"]}

                    self.assertEqual(set(by_source.keys()), {"Referral", "Cold Outreach", "Website"})
                    self.assertEqual(by_source["Referral"]["total_deals"], 2)
                    self.assertEqual(by_source["Referral"]["won_deals"], 1)
                    self.assertEqual(by_source["Referral"]["won_revenue"], 120000.0)
                    self.assertEqual(by_source["Referral"]["conversion_rate"], 50.0)
                    self.assertEqual(by_source["Cold Outreach"]["won_deals"], 0)
                    self.assertEqual(by_source["Cold Outreach"]["conversion_rate"], 0.0)
                    self.assertEqual(by_source["Website"]["total_deals"], 1)
                    self.assertEqual(by_source["Website"]["won_deals"], 0)
                    self.assertEqual(by_source["Website"]["conversion_rate"], 0.0)


class TestCsvImportExport(unittest.TestCase):
    """Comprehensive tests for CSV header normalization, validation, deduplication, and round-trip export."""

    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.env_patch = patch.dict(
            os.environ,
            {
                "DATABASE_URL": "",
                "QN_SEED_DEMO": "0",
                "CRM_DB_PATH": str(Path(self.tmp_dir.name) / "csv_test.sqlite3"),
            },
            clear=False,
        )
        self.env_patch.start()

        from backend.main import app

        self.client_ctx = TestClient(app)
        self.client = self.client_ctx.__enter__()
        self.client.post(
            "/api/admin/login",
            json={"identifier": os.getenv("QN_ADMIN_USER", "admin"), "password": os.getenv("QN_ADMIN_PASSWORD", "demo-change-me")},
        )
        self.client.post(
            "/api/admin/login",
            json={"identifier": os.getenv("QN_ADMIN_USER", "admin"), "password": os.getenv("QN_ADMIN_PASSWORD", "demo-change-me")},
        )

    def tearDown(self) -> None:
        self.client_ctx.__exit__(None, None, None)
        self.env_patch.stop()
        self.tmp_dir.cleanup()

    def _upload_csv(self, content: str | bytes, filename: str = "leads.csv"):
        data = content.encode("utf-8") if isinstance(content, str) else content
        return self.client.post(
            "/api/leads/import",
            files={"file": (filename, data, "text/csv")},
        )

    def test_header_normalization_helpers(self) -> None:
        self.assertEqual(normalize_csv_header("\ufeff  Name  "), "name")
        self.assertEqual(normalize_csv_header("  Full   Name "), "name")
        self.assertEqual(normalize_csv_header("Company-Name"), "company")
        self.assertEqual(normalize_csv_header("  Deal   Value "), "deal_value")
        self.assertEqual(normalize_csv_header("Amount"), "deal_value")
        self.assertEqual(normalize_csv_header("value"), "deal_value")
        self.assertEqual(normalize_csv_header("last-contact   date"), "last_contact_date")
        self.assertEqual(normalize_csv_header("follow-up date"), "follow_up_date")
        self.assertEqual(normalize_csv_header("Service"), "service_name")

    def test_missing_required_headers_and_empty_file_return_400(self) -> None:
        cases = [
            ("", "empty"),
            ("   \n\n", "empty"),
            ("company,email,deal value\nDemo,d@d.example,1000\n", "name"),
            ("name,email,deal value\nAlice,a@a.example,1000\n", "company"),
            ("email,phone,amount\na@a.example,999,1000\n", "name, company"),
        ]
        for content, expected_substr in cases:
            with self.subTest(expected=expected_substr):
                res = self._upload_csv(content)
                self.assertEqual(res.status_code, 400)
                self.assertIn(expected_substr, res.json()["detail"].lower())

    def test_header_aliases_whitespace_and_utf8_bom(self) -> None:
        csv_text = (
            "  Full   Name , Company-Name , Email Address , Amount , Pipeline-Stage , "
            "  last-contact   date  , follow-up date , Service \n"
            'Neha Verma,Apex Mfg,neha@apex.example,"₹1,20,000",Proposal Sent,2026-12-27,2026-12-30,AI chatbot\n'
        )
        res = self._upload_csv(csv_text.encode("utf-8-sig"))
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["imported"], 1)
        self.assertEqual(body["skipped"], 0)
        self.assertEqual(body["errors"], [])

        deals = self.client.get("/api/deals").json()
        self.assertEqual(len(deals), 1)
        deal = deals[0]
        self.assertEqual(deal["name"], "Neha Verma")
        self.assertEqual(deal["company"], "Apex Mfg")
        self.assertEqual(deal["deal_value"], 120000.0)
        self.assertEqual(deal["stage"], "Proposal Sent")
        self.assertEqual(deal["last_contact_date"], "2026-12-27")
        self.assertEqual(deal["follow_up_date"], "2026-12-30")
        self.assertEqual(deal["service_name"], "AI chatbot")

    def test_duplicate_header_alias_warns_and_uses_first_non_empty(self) -> None:
        csv_text = (
            "name,company,amount,deal value\n"
            'Aarav One,Beta Co,,95000\n'
        )
        res = self._upload_csv(csv_text)
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["imported"], 1)
        self.assertTrue(any(w["field"] == "deal_value" for w in body["warnings"]))
        deals = self.client.get("/api/deals").json()
        self.assertEqual(deals[0]["deal_value"], 95000.0)

    def test_valid_formatted_deal_values(self) -> None:
        valid_cases = [
            ("", 0.0),
            ("0", 0.0),
            ("120000", 120000.0),
            ("120000.50", 120000.5),
            ("₹1,20,000", 120000.0),
            ("₹ 12,34,567.89", 1234567.89),
            ("120,000", 120000.0),
            ("1,234,567", 1234567.0),
            ("INR 95,000", 95000.0),
            ("Rs. 75,000", 75000.0),
        ]
        for raw, expected in valid_cases:
            with self.subTest(raw=raw):
                val, err = parse_csv_deal_value(raw)
                self.assertIsNone(err)
                self.assertAlmostEqual(val, expected)

        csv_text = (
            "name,company,value\n"
            'Lead A,Comp A,"₹1,20,000"\n'
            'Lead B,Comp B,"120,000"\n'
            'Lead C,Comp C,"INR 1,35,000"\n'
            "Lead D,Comp D,\n"
        )
        res = self._upload_csv(csv_text)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["imported"], 4)
        self.assertEqual(res.json()["skipped"], 0)
        values = {d["name"]: d["deal_value"] for d in self.client.get("/api/deals").json()}
        self.assertEqual(
            values,
            {"Lead A": 120000.0, "Lead B": 120000.0, "Lead C": 135000.0, "Lead D": 0.0},
        )

    def test_negative_invalid_and_non_finite_deal_values_are_rejected(self) -> None:
        bad_values = ["-5000", "-₹1,000", "₹-500", "abc", "NaN", "inf", "-inf", "Infinity", "1e309", "1,23", "₹"]
        for bad in bad_values:
            with self.subTest(bad=bad):
                val, err = parse_csv_deal_value(bad)
                self.assertIsNone(val)
                self.assertIsNotNone(err)

        csv_text = (
            "name,company,deal value\n"
            "Neg Lead,Neg Co,-5000\n"
            'Bad Curr,Bad Co,"₹-1,000"\n'
            "Text Lead,Text Co,abc\n"
            "Nan Lead,Nan Co,NaN\n"
            "Inf Lead,Inf Co,inf\n"
            "Valid Lead,Valid Co,50000\n"
        )
        res = self._upload_csv(csv_text)
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["imported"], 1)
        self.assertEqual(body["skipped"], 5)
        self.assertEqual(len(body["errors"]), 5)
        self.assertTrue(all(e["field"] == "deal_value" for e in body["errors"]))
        deals = self.client.get("/api/deals").json()
        self.assertEqual(len(deals), 1)
        self.assertEqual(deals[0]["name"], "Valid Lead")

    def test_stage_and_date_validation(self) -> None:
        self.assertEqual(validate_csv_stage(""), ("New", None, None))
        stage, warn, err = validate_csv_stage("proposal sent")
        self.assertEqual(stage, "Proposal Sent")
        self.assertIsNotNone(warn)
        self.assertIsNone(err)
        self.assertIsNotNone(validate_csv_stage("Won")[2])

        self.assertIsNotNone(validate_csv_iso_date("29-12-2026", "last_contact_date")[1])
        self.assertIsNotNone(validate_csv_iso_date("2026/12/29", "last_contact_date")[1])
        self.assertIsNotNone(validate_csv_iso_date("20261229", "last_contact_date")[1])
        self.assertIsNotNone(validate_csv_iso_date("2026-02-30", "follow_up_date")[1])

        csv_text = (
            "name,company,deal value,stage,last contact date,follow_up_date\n"
            "Bad Stage,Co1,10000,Pending,2026-12-28,2026-12-30\n"
            "Bad LCD,Co2,10000,New,28-12-2026,2026-12-30\n"
            "Bad FUD,Co3,10000,New,2026-12-28,2026-02-30\n"
            "Case Stage,Co4,20000,proposal sent,,\n"
            "Closed Warn,Co5,30000,Closed-Won,2026-12-20,2026-12-30\n"
        )
        res = self._upload_csv(csv_text)
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["imported"], 2)
        self.assertEqual(body["skipped"], 3)
        self.assertEqual({e["field"] for e in body["errors"]}, {"stage", "last_contact_date", "follow_up_date"})
        self.assertTrue(any(w["field"] == "stage" for w in body["warnings"]))
        self.assertTrue(any(w["field"] == "follow_up_date" for w in body["warnings"]))

    def test_duplicate_email_name_company_and_reimport(self) -> None:
        initial_csv = (
            "name,company,email,phone,source,deal value,stage,last contact date\n"
            "Neha Verma,Apex Mfg,neha@apex.example,+91-98111-22001,Website,120000,New,2026-12-27\n"
            "Dup Email,Other Co,NEHA@APEX.EXAMPLE,+91-98111-22009,Referral,50000,New,2026-12-27\n"
            "neha  verma,apex mfg,,+91-98111-22010,LinkedIn,60000,New,2026-12-27\n"
            "Siddharth Rao,BrightEdu Tech,sid@brightedu.example,+91-98111-22002,Referral,180000,Proposal Sent,2026-12-26\n"
        )
        first = self._upload_csv(initial_csv)
        self.assertEqual(first.status_code, 200)
        first_body = first.json()
        self.assertEqual(first_body["imported"], 2)
        self.assertEqual(first_body["skipped"], 2)
        self.assertEqual(len(first_body["warnings"]), 2)
        self.assertIn("email", first_body["warnings"][0]["message"].lower())
        self.assertIn("duplicate", first_body["warnings"][1]["message"].lower())

        # Re-importing the exact same CSV creates zero duplicates
        second = self._upload_csv(initial_csv)
        self.assertEqual(second.status_code, 200)
        second_body = second.json()
        self.assertEqual(second_body["imported"], 0)
        self.assertEqual(second_body["skipped"], 4)
        self.assertEqual(len(second_body["warnings"]), 4)
        self.assertEqual(len(self.client.get("/api/deals").json()), 2)

    def test_export_includes_new_columns_and_round_trips_losslessly(self) -> None:
        seed_csv = (
            "name,company,email,phone,source,deal value,stage,last contact date,service_name,follow_up_date\n"
            "Arjun Menon,Coastal Spice Exports,arjun@coastal.example,+91-98111-22004,Quote Portal,250000,Proposal Sent,2026-12-23,Web application or custom portal,2026-12-28\n"
            "Rajesh Gupta,MetroPack Industries,rajesh@metropack.example,+91-98111-22006,Website,105000,Closed-Won,2026-12-24,Workflow automation,\n"
        )
        imp1 = self._upload_csv(seed_csv)
        self.assertEqual(imp1.status_code, 200)
        self.assertEqual(imp1.json()["imported"], 2)

        exp = self.client.get("/api/leads/export")
        self.assertEqual(exp.status_code, 200)
        rows = list(csv.reader(io.StringIO(exp.text)))
        self.assertEqual(
            rows[0],
            [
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
            ],
        )
        self.assertEqual(len(rows), 3)

        # Re-importing into the same DB skips duplicates
        reimp_same = self._upload_csv(exp.text)
        self.assertEqual(reimp_same.status_code, 200)
        self.assertEqual(reimp_same.json()["imported"], 0)
        self.assertEqual(reimp_same.json()["skipped"], 2)

        # Re-importing into a brand-new DB preserves service_name and follow_up_date
        with tempfile.TemporaryDirectory() as fresh_dir:
            with patch.dict(
                os.environ,
                {
                    "DATABASE_URL": "",
                    "QN_SEED_DEMO": "0",
                    "CRM_DB_PATH": str(Path(fresh_dir) / "roundtrip.sqlite3"),
                },
                clear=False,
            ):
                from backend.main import app

                with TestClient(app) as fresh_client:
                    fresh_client.post(
                        "/api/admin/login",
                        json={"identifier": os.getenv("QN_ADMIN_USER", "admin"), "password": os.getenv("QN_ADMIN_PASSWORD", "demo-change-me")},
                    )
                    imp2 = fresh_client.post(
                        "/api/leads/import",
                        files={"file": ("export.csv", exp.text.encode("utf-8"), "text/csv")},
                    )
                    self.assertEqual(imp2.status_code, 200)
                    self.assertEqual(imp2.json()["imported"], 2)
                    deals = {d["name"]: d for d in fresh_client.get("/api/deals").json()}
                    self.assertEqual(deals["Arjun Menon"]["service_name"], "Web application or custom portal")
                    self.assertEqual(deals["Arjun Menon"]["follow_up_date"], "2026-12-28")
                    self.assertEqual(deals["Arjun Menon"]["deal_value"], 250000.0)
                    self.assertEqual(deals["Rajesh Gupta"]["service_name"], "Workflow automation")
                    self.assertEqual(deals["Rajesh Gupta"]["follow_up_date"], "")
                    self.assertEqual(deals["Rajesh Gupta"]["stage"], "Closed-Won")


class TestCsvFormulaInjection(unittest.TestCase):
    """Security tests for CSV formula injection protection (CWE-1236) and round-tripping."""

    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp_dir.name) / "formula_test.sqlite3"
        self.env_patch = patch.dict(
            os.environ,
            {
                "DATABASE_URL": "",
                "QN_SEED_DEMO": "0",
                "CRM_DB_PATH": str(self.db_path),
            },
            clear=False,
        )
        self.env_patch.start()

        from backend.main import app

        self.client_ctx = TestClient(app)
        self.client = self.client_ctx.__enter__()
        self.client.post(
            "/api/admin/login",
            json={"identifier": os.getenv("QN_ADMIN_USER", "admin"), "password": os.getenv("QN_ADMIN_PASSWORD", "demo-change-me")},
        )

    def tearDown(self) -> None:
        self.client_ctx.__exit__(None, None, None)
        self.env_patch.stop()
        self.tmp_dir.cleanup()

    def test_sanitize_csv_cell_triggers_spaces_and_non_strings(self) -> None:
        dangerous = [
            "=1+1",
            "+91-98111-22001",
            "-100",
            "@SUM(1,2)",
            "\t=1+1",
            "\r=1+1",
            "\n=1+1",
            "  =1+1",
            "   +91-98111-22001",
            " -50",
            "  @SUM(1,2)",
            "  \t=1+1",
        ]
        for value in dangerous:
            with self.subTest(value=value):
                self.assertEqual(sanitize_csv_cell(value), "'" + value)

        safe = ["Neha Verma", "Apex Manufacturing", "a@b.example", "'O'Reilly", "a=b", "", "   "]
        for value in safe:
            with self.subTest(safe=value):
                self.assertEqual(sanitize_csv_cell(value), value)

        for non_str in (120000.0, 0, 42, None):
            with self.subTest(non_str=non_str):
                self.assertEqual(sanitize_csv_cell(non_str), non_str)

    def test_unescape_csv_formula_prefix_preserves_normal_apostrophes(self) -> None:
        self.assertEqual(unescape_csv_formula_prefix("'=1+1"), "=1+1")
        self.assertEqual(unescape_csv_formula_prefix("'+91-98111-22001"), "+91-98111-22001")
        self.assertEqual(unescape_csv_formula_prefix("'-100"), "-100")
        self.assertEqual(unescape_csv_formula_prefix("'@SUM(1,2)"), "@SUM(1,2)")
        self.assertEqual(unescape_csv_formula_prefix("'\t=1+1"), "\t=1+1")
        self.assertEqual(unescape_csv_formula_prefix("'\r=1+1"), "\r=1+1")
        self.assertEqual(unescape_csv_formula_prefix("'\n=1+1"), "\n=1+1")
        self.assertEqual(unescape_csv_formula_prefix("'  =1+1"), "  =1+1")
        self.assertEqual(unescape_csv_formula_prefix("'   +91-98111-22001"), "   +91-98111-22001")

        # Ordinary apostrophes remain untouched
        self.assertEqual(unescape_csv_formula_prefix("'O'Reilly"), "'O'Reilly")
        self.assertEqual(unescape_csv_formula_prefix("'hello"), "'hello")
        self.assertEqual(unescape_csv_formula_prefix("'"), "'")
        self.assertEqual(unescape_csv_formula_prefix(""), "")
        # Double apostrophe is not unescaped past the first char (second char is `'`, not a trigger)
        self.assertEqual(unescape_csv_formula_prefix("''=1+1"), "''=1+1")

    def test_export_sanitizes_all_nine_text_columns_and_keeps_deal_value_numeric(self) -> None:
        create_res = self.client.post(
            "/api/deals",
            json={
                "name": "=name",
                "company": "+company",
                "email": "-email@example.com",
                "phone": "@phone",
                "source": "\t=source",
                "service_name": "\r=service",
                "deal_value": 120000.5,
                "stage": "New",
                "last_contact_date": "\n=lcd",
                "follow_up_date": "  =fud",
            },
        )
        self.assertEqual(create_res.status_code, 201)
        deal_id = create_res.json()["id"]

        # Set raw stage and leading-whitespace triggers directly in DB to verify defense-in-depth on all 9 text columns
        with closing(sqlite3.connect(self.db_path)) as conn, conn:
            conn.execute(
                "UPDATE crm_deals SET source = ?, service_name = ?, stage = ?, last_contact_date = ?, follow_up_date = ? WHERE id = ?",
                ("\t=source", "\r=service", "=stage", "\n=lcd", "  =fud", deal_id),
            )

        exp = self.client.get("/api/leads/export")
        self.assertEqual(exp.status_code, 200)
        self.assertIn("qwerty_nova_leads.csv", exp.headers.get("content-disposition", ""))

        rows = list(csv.reader(io.StringIO(exp.text, newline="")))
        self.assertEqual(
            rows[0],
            [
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
            ],
        )
        self.assertEqual(
            rows[1],
            [
                "'=name",
                "'+company",
                "'-email@example.com",
                "'@phone",
                "'\t=source",
                "120000.5",
                "'=stage",
                "'\n=lcd",
                "'\r=service",
                "'  =fud",
            ],
        )

        # Confirm DB retained original unmodified values
        stored = self.client.get("/api/deals").json()[0]
        self.assertEqual(stored["name"], "=name")
        self.assertEqual(stored["company"], "+company")
        self.assertEqual(stored["deal_value"], 120000.5)

    def test_export_handles_commas_and_quotes_with_formula_triggers(self) -> None:
        payload = '=SUM(1,2),"quoted"'
        create_res = self.client.post(
            "/api/deals",
            json={
                "name": "Quote Lead",
                "company": payload,
                "email": "quote@example.com",
                "phone": "+91-98111-22099",
                "deal_value": 0,
                "stage": "New",
            },
        )
        self.assertEqual(create_res.status_code, 201)

        exp = self.client.get("/api/leads/export")
        self.assertEqual(exp.status_code, 200)
        self.assertIn('"\'=SUM(1,2),""quoted"""', exp.text)

        rows = list(csv.reader(io.StringIO(exp.text, newline="")))
        self.assertEqual(rows[1][1], "'" + payload)
        self.assertEqual(rows[1][5], "0.0")

        with tempfile.TemporaryDirectory() as fresh_dir:
            with patch.dict(
                os.environ,
                {
                    "DATABASE_URL": "",
                    "QN_SEED_DEMO": "0",
                    "CRM_DB_PATH": str(Path(fresh_dir) / "quote_rt.sqlite3"),
                },
                clear=False,
            ):
                from backend.main import app

                with TestClient(app) as fresh_client:
                    fresh_client.post(
                        "/api/admin/login",
                        json={"identifier": os.getenv("QN_ADMIN_USER", "admin"), "password": os.getenv("QN_ADMIN_PASSWORD", "demo-change-me")},
                    )
                    imp = fresh_client.post(
                        "/api/leads/import",
                        files={"file": ("export.csv", exp.text.encode("utf-8"), "text/csv")},
                    )
                    self.assertEqual(imp.status_code, 200)
                    self.assertEqual(imp.json()["imported"], 1)
                    stored = fresh_client.get("/api/deals").json()[0]
                    self.assertEqual(stored["company"], payload)
                    self.assertEqual(stored["phone"], "+91-98111-22099")

    def test_indian_phone_roundtrip_and_repeated_export_import_cycles(self) -> None:
        deals_to_seed = [
            {
                "name": "Neha Verma",
                "company": "Apex Manufacturing",
                "email": "neha@apexmfg.example",
                "phone": "+91-98111-22001",
                "source": "Website",
                "service_name": "AI chatbot",
                "deal_value": 120000,
                "stage": "New",
                "last_contact_date": "2026-12-27",
                "follow_up_date": "2026-12-31",
            },
            {
                "name": "'O'Reilly",
                "company": "Placeholder Co",
                "email": "formula@example.com",
                "phone": "+91-98111-22002",
                "source": "Referral",
                "service_name": "Voice AI agent",
                "deal_value": 180000,
                "stage": "Proposal Sent",
                "last_contact_date": "2026-12-26",
                "follow_up_date": "2026-12-29",
            },
        ]
        created_ids = []
        for deal in deals_to_seed:
            res = self.client.post("/api/deals", json=deal)
            self.assertEqual(res.status_code, 201)
            created_ids.append(res.json()["id"])

        # Preserve leading spaces and tab directly in DB (POST /api/deals strips those fields)
        with closing(sqlite3.connect(self.db_path)) as conn, conn:
            conn.execute(
                "UPDATE crm_deals SET company = ?, service_name = ? WHERE id = ?",
                ("  @Formula Co", "\t=Voice AI agent", created_ids[1]),
            )

        # Cycle 1 export: triggers and +91 phones are sanitized with a single apostrophe
        exp1 = self.client.get("/api/leads/export")
        self.assertEqual(exp1.status_code, 200)
        rows1 = list(csv.reader(io.StringIO(exp1.text, newline="")))
        self.assertEqual(rows1[1][3], "'+91-98111-22001")
        self.assertEqual(rows1[1][5], "120000.0")
        self.assertEqual(rows1[2][0], "'O'Reilly")
        self.assertEqual(rows1[2][1], "'  @Formula Co")
        self.assertEqual(rows1[2][3], "'+91-98111-22002")
        self.assertEqual(rows1[2][8], "'\t=Voice AI agent")

        # Cycle 2: import into fresh DB and re-export -> identical CSV, no duplicate apostrophes
        with tempfile.TemporaryDirectory() as db2_dir:
            with patch.dict(
                os.environ,
                {
                    "DATABASE_URL": "",
                    "QN_SEED_DEMO": "0",
                    "CRM_DB_PATH": str(Path(db2_dir) / "cycle2.sqlite3"),
                },
                clear=False,
            ):
                from backend.main import app

                with TestClient(app) as client2:
                    client2.post(
                        "/api/admin/login",
                        json={"identifier": os.getenv("QN_ADMIN_USER", "admin"), "password": os.getenv("QN_ADMIN_PASSWORD", "demo-change-me")},
                    )
                    imp2 = client2.post(
                        "/api/leads/import",
                        files={"file": ("cycle1.csv", exp1.text.encode("utf-8"), "text/csv")},
                    )
                    self.assertEqual(imp2.status_code, 200)
                    self.assertEqual(imp2.json()["imported"], 2)

                    by_email = {d["email"]: d for d in client2.get("/api/deals").json()}
                    self.assertEqual(by_email["neha@apexmfg.example"]["phone"], "+91-98111-22001")
                    self.assertEqual(by_email["neha@apexmfg.example"]["service_name"], "AI chatbot")
                    self.assertEqual(by_email["neha@apexmfg.example"]["follow_up_date"], "2026-12-31")
                    self.assertEqual(by_email["formula@example.com"]["name"], "'O'Reilly")
                    self.assertEqual(by_email["formula@example.com"]["company"], "  @Formula Co")
                    self.assertEqual(by_email["formula@example.com"]["phone"], "+91-98111-22002")
                    self.assertEqual(by_email["formula@example.com"]["service_name"], "\t=Voice AI agent")

                    exp2 = client2.get("/api/leads/export")
                    self.assertEqual(exp2.status_code, 200)
                    self.assertEqual(exp2.text, exp1.text)
                    self.assertNotIn("''+", exp2.text)
                    self.assertNotIn("'' ", exp2.text)
                    self.assertNotIn("''\t", exp2.text)

                    # Re-importing into the same DB still detects duplicates cleanly
                    reimp = client2.post(
                        "/api/leads/import",
                        files={"file": ("cycle2.csv", exp2.text.encode("utf-8"), "text/csv")},
                    )
                    self.assertEqual(reimp.status_code, 200)
                    self.assertEqual(reimp.json()["imported"], 0)
                    self.assertEqual(reimp.json()["skipped"], 2)


class TestAdminAuth(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.env_patch = patch.dict(
            os.environ,
            {
                "DATABASE_URL": "",
                "CRM_DB_PATH": str(Path(self.tmp_dir.name) / "auth_test.sqlite3"),
                "QN_ADMIN_USER": "admin",
                "QN_ADMIN_PASSWORD": "demo-change-me",
                "QN_ADMIN_EMAILS": "boss@qwertynova.example",
            },
            clear=False,
        )
        self.env_patch.start()
        from backend.main import app

        self.client_ctx = TestClient(app)
        self.client = self.client_ctx.__enter__()

    def tearDown(self) -> None:
        self.client_ctx.__exit__(None, None, None)
        self.env_patch.stop()
        self.tmp_dir.cleanup()

    def test_requires_admin_auth_on_crm_endpoints(self) -> None:
        for method, path in [
            ("GET", "/api/deals"),
            ("GET", "/api/pipeline/summary"),
            ("GET", "/api/follow-ups"),
            ("GET", "/api/leads/export"),
        ]:
            res = self.client.request(method, path)
            self.assertEqual(res.status_code, 401, f"Expected 401 for {path}")

        self.assertEqual(self.client.get("/api/health").status_code, 200)
        self.assertFalse(self.client.get("/api/admin/session").json()["authenticated"])

    def test_id_password_login_and_logout(self) -> None:
        bad = self.client.post("/api/admin/login", json={"identifier": "admin", "password": "wrong"})
        self.assertEqual(bad.status_code, 401)

        ok = self.client.post("/api/admin/login", json={"identifier": "admin", "password": "demo-change-me"})
        self.assertEqual(ok.status_code, 200)
        self.assertTrue(ok.json()["authenticated"])
        self.assertEqual(ok.json()["role"], "admin")

        self.assertEqual(self.client.get("/api/deals").status_code, 200)

        out = self.client.post("/api/admin/logout")
        self.assertEqual(out.status_code, 200)
        self.assertFalse(out.json()["authenticated"])
        self.assertEqual(self.client.get("/api/deals").status_code, 401)

    def test_non_admin_portal_user_rejected(self) -> None:
        import hashlib

        salt = "testsalt"
        dk = hashlib.pbkdf2_hmac("sha256", b"ClientPass123!", salt.encode(), 120_000).hex()
        fake_client = {
            "username": "client1",
            "email": "client1@example.com",
            "full_name": "Client User",
            "password_hash": f"pbkdf2_sha256${salt}${dk}",
            "role": "client",
        }
        with patch("backend.auth._lookup_portal_user", return_value=fake_client):
            res = self.client.post("/api/admin/login", json={"identifier": "client1", "password": "ClientPass123!"})
            self.assertEqual(res.status_code, 403)

    def test_google_login_admin_only(self) -> None:
        with patch("backend.auth.verify_google_id_token", return_value={"email": "outsider@example.com", "name": "Outsider", "picture": ""}), \
             patch("backend.auth._lookup_portal_user", return_value=None):
            res = self.client.post("/api/admin/google", json={"credential": "x" * 20})
            self.assertEqual(res.status_code, 403)

        with patch("backend.auth.verify_google_id_token", return_value={"email": "boss@qwertynova.example", "name": "Boss", "picture": ""}), \
             patch("backend.auth._lookup_portal_user", return_value=None):
            res = self.client.post("/api/admin/google", json={"credential": "x" * 20})
            self.assertEqual(res.status_code, 200)
            self.assertTrue(res.json()["authenticated"])
            self.assertEqual(self.client.get("/api/deals").status_code, 200)

    def test_login_rate_limiting_returns_429(self) -> None:
        from backend.auth import _FAILED_LOGINS

        _FAILED_LOGINS.clear()
        for _ in range(10):
            r = self.client.post("/api/admin/login", json={"identifier": "admin", "password": "wrong"})
            self.assertEqual(r.status_code, 401)
        blocked = self.client.post("/api/admin/login", json={"identifier": "admin", "password": "wrong"})
        self.assertEqual(blocked.status_code, 429)
        _FAILED_LOGINS.clear()


class TestProductionEnhancements(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.env_patch = patch.dict(
            os.environ,
            {
                "DATABASE_URL": "",
                "CRM_DB_PATH": str(Path(self.tmp_dir.name) / "prod_enh.sqlite3"),
            },
            clear=False,
        )
        self.env_patch.start()
        from backend.main import app

        self.client_ctx = TestClient(app)
        self.client = self.client_ctx.__enter__()
        self.client.post(
            "/api/admin/login",
            json={"identifier": os.getenv("QN_ADMIN_USER", "admin"), "password": os.getenv("QN_ADMIN_PASSWORD", "demo-change-me")},
        )

    def tearDown(self) -> None:
        self.client_ctx.__exit__(None, None, None)
        self.env_patch.stop()
        self.tmp_dir.cleanup()

    def test_deep_health_and_deal_filters(self) -> None:
        h = self.client.get("/api/health?check_db=1")
        self.assertEqual(h.status_code, 200)
        self.assertEqual(h.json()["db"], "ok")

        d1 = self.client.post("/api/deals", json={"name": "Alice", "company": "Alpha", "source": "Referral", "deal_value": 100000, "stage": "Closed-Won"}).json()
        self.client.post("/api/deals", json={"name": "Bob", "company": "Beta", "source": "LinkedIn", "deal_value": 50000, "stage": "Closed-Lost", "loss_reason": "Budget"})

        filtered = self.client.get("/api/deals?stage=Closed-Won&q=Alpha").json()
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]["id"], d1["id"])

        summary = self.client.get("/api/pipeline/summary").json()
        self.assertEqual(summary["win_rate"], 50.0)
        self.assertEqual(summary["avg_deal_value"], 75000.0)

    def test_smart_engagement_scoring_excludes_system_notes(self) -> None:
        d = self.client.post("/api/deals", json={"name": "Cara", "company": "Gamma", "deal_value": 100000, "stage": "New"}).json()
        # Only system note ("Deal created in stage 'New'") -> engagement should be 0
        self.assertEqual(d["score_breakdown"]["engagement"], 0)

        # Log a call (+10) and email (+7) -> engagement should be 17
        self.client.post(f"/api/deals/{d['id']}/activities", json={"activity_type": "call", "note": "Intro call"})
        after = self.client.post(f"/api/deals/{d['id']}/activities", json={"activity_type": "email", "note": "Sent deck"}).json()
        self.assertEqual(after["score_breakdown"]["engagement"], 17)

    def test_csv_auto_convert_dates_and_duplicate_update(self) -> None:
        csv_1 = (
            "name,company,email,phone,source,deal value,stage,last contact date\n"
            "Test A,Comp A,testa@example.com,9888888888,Website,100000,New,27-12-2026\n"
        )
        res1 = self.client.post(
            "/api/leads/import",
            files={"file": ("leads.csv", csv_1.encode("utf-8"), "text/csv")},
            data={"default_service": "AI chatbot", "auto_convert_dates": "true"},
        )
        self.assertEqual(res1.status_code, 200)
        self.assertEqual(res1.json()["imported"], 1)
        deal = self.client.get("/api/deals?q=Comp%20A").json()[0]
        self.assertEqual(deal["service_name"], "AI chatbot")
        self.assertEqual(deal["last_contact_date"], "2026-12-27")

        # Re-import with on_duplicate=update and higher deal_value + stage
        csv_2 = (
            "name,company,email,phone,source,deal value,stage,last contact date\n"
            "Test A,Comp A,testa@example.com,9888888888,Website,150000,Proposal Sent,2026-12-29\n"
        )
        res2 = self.client.post(
            "/api/leads/import",
            files={"file": ("leads.csv", csv_2.encode("utf-8"), "text/csv")},
            data={"on_duplicate": "update"},
        )
        self.assertEqual(res2.status_code, 200)
        self.assertEqual(res2.json()["imported"], 1)
        updated = self.client.get("/api/deals?q=Comp%20A").json()[0]
        self.assertEqual(updated["deal_value"], 150000.0)
        self.assertEqual(updated["stage"], "Proposal Sent")


if __name__ == "__main__":
    unittest.main()
