import asyncio
import unittest
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from unittest.mock import AsyncMock, patch

import httpx

from backend.app import app
from backend import auth


class ApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        transport = httpx.ASGITransport(app=app)
        self.client = httpx.AsyncClient(transport=transport, base_url="http://test")

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_health_endpoint(self):
        response = await self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    async def test_dashboard_and_static_assets_are_served(self):
        dashboard = await self.client.get("/", follow_redirects=False)
        self.assertEqual(dashboard.status_code, 307)
        self.assertEqual(dashboard.headers["location"], "/login")
        protected_asset = await self.client.get("/static/index.html", follow_redirects=False)
        self.assertEqual(protected_asset.status_code, 307)
        login_page = await self.client.get("/login")
        self.assertEqual(login_page.status_code, 200)
        self.assertIn("EMAIL OR USERNAME", login_page.text)
        self.assertEqual(login_page.headers["cache-control"], "no-store, private")
        self.assertEqual((await self.client.get("/static/app.js")).status_code, 200)
        self.assertEqual((await self.client.get("/static/styles.css")).status_code, 200)
        self.assertEqual((await self.client.get("/static/chatbot.js")).status_code, 200)
        self.assertEqual((await self.client.get("/static/chatbot.css")).status_code, 200)

    async def test_dashboard_data_and_chat_endpoints_require_authentication(self):
        requests = [
            self.client.get("/api/monitor?latitude=0&longitude=0"),
            self.client.get("/api/events"),
            self.client.get("/api/predict/flood?latitude=0&longitude=0"),
            self.client.post("/api/chat", json={"message": "How do I prepare?"}),
        ]
        responses = await asyncio.gather(*requests)
        self.assertEqual([response.status_code for response in responses], [401] * 4)

    async def test_public_event_feed_remains_available_before_login(self):
        alerts = [{"title": "Public alert", "published": datetime.now(timezone.utc).isoformat()}]
        with patch("backend.app.fetch_gdacs", new=AsyncMock(return_value=alerts)):
            response = await self.client.get("/api/public/events")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"alerts": alerts})

    async def test_monitor_validates_coordinates(self):
        with patch.object(auth, "current_user", return_value="test-user"):
            response = await self.client.get("/api/monitor?latitude=91&longitude=0")
        self.assertEqual(response.status_code, 422)

    async def test_kochi_and_maldives_resolve_without_external_geocoding(self):
        with patch.object(auth, "current_user", return_value="test-user"):
            with patch("backend.app.httpx.AsyncClient") as provider:
                for query, name, latitude, longitude in (
                    ("Kochi", "Kochi, Kerala, India", 9.93988, 76.26022),
                    ("Cochin", "Kochi, Kerala, India", 9.93988, 76.26022),
                    ("Maldives", "Maldives", 3.2, 73.0),
                ):
                    response = await self.client.get("/api/places", params={"q": query})
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.json()["place"], {
                        "name": name, "latitude": latitude, "longitude": longitude,
                    })
                provider.assert_not_called()

    async def test_place_search_falls_back_when_photon_is_unavailable(self):
        provider = AsyncMock()
        provider.__aenter__.return_value = provider
        provider.get.side_effect = [
            httpx.ConnectError("Photon unavailable"),
            httpx.Response(200, request=httpx.Request("GET", "https://geocoding-api.open-meteo.com/v1/search"),
                           json={"results": [{
                               "name": "Tokyo", "admin1": "Tokyo", "country": "Japan",
                               "latitude": 35.69, "longitude": 139.69,
                           }]}),
        ]
        with patch.object(auth, "current_user", return_value="test-user"):
            with patch("backend.app.httpx.AsyncClient", return_value=provider):
                response = await self.client.get("/api/places", params={"q": "Tokyo"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["place"], {"name": "Tokyo, Japan", "latitude": 35.69, "longitude": 139.69})

    async def test_monitor_passes_validated_parameters_to_service(self):
        payload = {"hazards": [], "sources": {}}
        with patch.object(auth, "current_user", return_value="test-user"):
            with patch("backend.app.get_monitor", new=AsyncMock(return_value=payload)) as get_monitor:
                response = await self.client.get(
                    "/api/monitor?latitude=37.5&longitude=-122.2&radius_km=500"
                )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), payload)
        get_monitor.assert_awaited_once_with(37.5, -122.2, 500)

    async def test_events_returns_gdacs_alerts(self):
        published = datetime.now(timezone.utc).isoformat()
        alerts = [{"title": "Test alert", "latitude": 10, "longitude": 20, "published": published}]
        with patch.object(auth, "current_user", return_value="test-user"):
            with patch("backend.app.fetch_gdacs", new=AsyncMock(return_value=alerts)) as fetch_gdacs:
                response = await self.client.get("/api/events")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"alerts": alerts})
        fetch_gdacs.assert_awaited_once()

    async def test_events_returns_all_alerts_from_last_five_days_newest_first(self):
        now = datetime.now(timezone.utc)
        alerts = [
            {
                "title": f"Recent {minute}",
                "published": format_datetime(now - timedelta(minutes=minute)),
            }
            for minute in range(25)
        ]
        alerts.extend([
            {"title": "Older than five days", "published": format_datetime(now - timedelta(days=6))},
            {"title": "Invalid date", "published": "not-a-date"},
            {"title": "Future event", "published": format_datetime(now + timedelta(days=1))},
        ])
        with patch.object(auth, "current_user", return_value="test-user"):
            with patch("backend.app.fetch_gdacs", new=AsyncMock(return_value=alerts)):
                response = await self.client.get("/api/events")

        returned = response.json()["alerts"]
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(returned), 25)
        self.assertEqual(returned[0]["title"], "Recent 0")
        self.assertEqual(returned[-1]["title"], "Recent 24")

    async def test_events_excludes_stale_invalid_and_future_dates(self):
        now = datetime.now(timezone.utc)
        alerts = [
            {"title": "Recent", "published": now.isoformat()},
            {"title": "Stale", "published": format_datetime(now - timedelta(days=6))},
            {"title": "Invalid", "published": "not-a-date"},
            {"title": "Future", "published": format_datetime(now + timedelta(days=1))},
        ]
        with patch.object(auth, "current_user", return_value="test-user"):
            with patch("backend.app.fetch_gdacs", new=AsyncMock(return_value=alerts)):
                response = await self.client.get("/api/events")

        self.assertEqual([alert["title"] for alert in response.json()["alerts"]], ["Recent"])

    async def test_events_reports_upstream_failure(self):
        with patch.object(auth, "current_user", return_value="test-user"):
            with patch("backend.app.fetch_gdacs", new=AsyncMock(side_effect=httpx.ConnectError("offline"))):
                response = await self.client.get("/api/events")

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["detail"], "GDACS event feed is unavailable.")


if __name__ == "__main__":
    unittest.main()
