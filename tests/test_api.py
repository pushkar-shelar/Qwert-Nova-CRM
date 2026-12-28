"""Automated tests for Qwerty Nova SMB CRM (including the Friday Demo flow)."""

import os
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient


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


if __name__ == "__main__":
    unittest.main()
