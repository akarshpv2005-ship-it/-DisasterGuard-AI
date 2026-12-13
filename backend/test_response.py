import io
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient
from PIL import Image

from backend import auth
from backend.app import app


class ResponseTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(auth, "DB_PATH", Path(directory) / "users.db"))
        self.enterContext(patch.dict("os.environ", {"DG_REPORT_ADMINS": "reviewer"}))
        self.user = "alice"
        app.dependency_overrides[auth.require_user] = lambda: self.user
        self.addCleanup(app.dependency_overrides.pop, auth.require_user)
        self.client = self.enterContext(TestClient(app))

    def test_report_visibility_review_and_duplicates(self):
        body = {
            "title": "Flooded crossing", "description": "Water is covering the crossing.",
            "category": "flood", "latitude": 10, "longitude": 76,
            "occurred": datetime.now(timezone.utc).isoformat(),
        }
        created = self.client.post("/api/response/reports", json=body)
        self.assertEqual(created.status_code, 201, created.text)
        endpoint = f"/api/response/reports/{created.json()['id']}"
        photo = f"{endpoint}/photo"
        invalid = self.client.put(photo, content=b"not an image", headers={"Content-Type": "image/jpeg"})
        self.assertEqual(invalid.status_code, 422)
        png = io.BytesIO()
        Image.new("RGB", (8, 8)).save(png, "PNG")
        self.client.put(photo, content=png.getvalue(), headers={"Content-Type": "image/png"}).raise_for_status()
        self.assertEqual(self.client.post("/api/response/reports", json=body).status_code, 409)
        self.assertEqual(self.client.patch(endpoint, json={"status": "Verified"}).status_code, 403)
        self.user = "bob"
        self.assertEqual(self.client.get("/api/response/reports").json(), {"items": [], "own": [], "queue": []})
        self.assertEqual(self.client.get(photo).status_code, 404)
        self.user = "reviewer"
        self.assertEqual(self.client.patch(endpoint, json={"status": "Verified"}).status_code, 200)
        self.user = "bob"
        public = self.client.get("/api/response/reports").json()["items"][0]
        self.assertEqual(public["status"], "Verified")
        self.assertNotIn("owner", public)
        self.assertEqual(self.client.get(photo).headers["content-type"], "image/jpeg")

    def test_family_sharing_requires_a_link_and_invite_is_single_use(self):
        created = self.client.post("/api/response/family/invite").json()
        self.client.post("/api/response/family/check-in", json={
            "status": "Safe", "location": {"latitude": 10, "longitude": 76},
        }).raise_for_status()
        self.user = "bob"
        self.assertEqual(self.client.get("/api/response/family").json(), [])
        self.client.post("/api/response/family/accept", json={"token": created["token"]}).raise_for_status()
        self.assertEqual(self.client.get("/api/response/family").json()[0]["latitude"], 10)
        self.assertEqual(self.client.post("/api/response/family/accept", json={"token": created["token"]}).status_code, 404)
        self.client.delete("/api/response/family/alice").raise_for_status()
        self.assertEqual(self.client.get("/api/response/family").json(), [])

    def test_notifications_deduplicate_and_remain_private(self):
        self.client.post("/api/response/watchlist", json={
            "name": "Home", "latitude": 10, "longitude": 76,
        }).raise_for_status()
        alert = {"title": "Source alert fixture", "latitude": 10, "longitude": 76, "alert_level": "Red"}
        with patch("backend.app._recent_events", AsyncMock(return_value={"alerts": [alert]})):
            path = "/api/response/notifications/refresh"
            self.assertEqual(self.client.post(path).json(), {"added": 1})
            self.assertEqual(self.client.post(path).json(), {"added": 0})
        endpoint = "/api/response/notifications"
        notification = self.client.get(endpoint).json()[0]
        self.client.patch(f"{endpoint}/{notification['id']}").raise_for_status()
        self.assertEqual(self.client.get(endpoint).json()[0]["read"], 1)
        self.user = "bob"
        self.assertEqual(self.client.get(endpoint).json(), [])
        self.assertEqual(self.client.patch(f"{endpoint}/{notification['id']}").status_code, 404)

    def test_bundled_history_and_summary(self):
        data = self.client.get("/api/intelligence/history?category=earthquake").json()
        self.assertGreater(data["total"], 0)
        event = data["items"][0]
        summary = self.client.post("/api/intelligence/incident-summary", json=event)
        self.assertEqual(summary.status_code, 200, summary.text)
        self.assertIsNone(summary.json()["exposed_population"])
        self.assertIn(event["title"], summary.json()["summary"])

    def test_cross_site_mutation_is_blocked(self):
        result = self.client.post("/api/response/family/invite", headers={"Sec-Fetch-Site": "cross-site"})
        self.assertEqual(result.status_code, 403)
