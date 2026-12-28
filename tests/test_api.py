"""Automated tests for Qwerty Nova SMB CRM (including the Friday Demo flow)."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import httpx
from fastapi.testclient import TestClient

from backend.logic import generate_ai_followup_draft, generate_followup_draft


class TestCrmApi(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        os.environ["DATABASE_URL"] = ""
        os.environ["QN_SEED_DEMO"] = "1"
        os.environ["CRM_DB_PATH"] = str(Path(self.tmp_dir.name) / "test_crm.sqlite3")

        from backend.main import app

        self.client_ctx = TestClient(app)
        self.client = self.client_ctx.__enter__()

    def tearDown(self) -> None:
        self.client_ctx.__exit__(None, None, None)
        self.tmp_dir.cleanup()

    def test_seed_and_summary(self) -> None:
        deals = self.client.get("/api/deals").json()
        self.assertGreaterEqual(len(deals), 8)

        summary = self.client.get("/api/pipeline/summary").json()
        self.assertGreater(summary["weighted_pipeline_value"], 0)
        self.assertGreater(summary["closed_won_revenue"], 0)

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

    def test_activity_log_and_followup_draft(self) -> None:
        deals = self.client.get("/api/deals").json()
        target = deals[0]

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


if __name__ == "__main__":
    unittest.main()
