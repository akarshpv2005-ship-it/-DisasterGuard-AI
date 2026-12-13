import concurrent.futures
import threading
import unittest
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from backend.app import app
from backend.auth import require_user
from backend.services import emergency_resources as service


PAYLOAD = {
    "osm3s": {"timestamp_osm_base": "2026-12-01T00:00:00Z"},
    "elements": [
        {"type": "node", "id": 1, "lat": 9.98, "lon": 76.284,
         "tags": {"healthcare": "clinic", "name": "Clinic fixture"}},
        {"type": "way", "id": 2, "center": {"lat": 9.968, "lon": 76.284},
         "tags": {"amenity": "hospital", "name": "Hospital fixture", "contact:phone": "123",
                  "addr:street": "Test street", "addr:city": "Test city"}},
        {"type": "relation", "id": 3, "center": {"lat": 9.97, "lon": 76.284},
         "tags": {"emergency:social_facility": "shelter"}},
        {"type": "node", "id": 4, "lat": 9.967, "lon": 76.284,
         "tags": {"amenity": "shelter"}},
    ],
}


class ResourceTests(unittest.TestCase):
    def setUp(self):
        for storage in (service._cache, service._failed, service._cooldowns):
            storage.clear()
            self.addCleanup(storage.clear)
        self.enterContext(patch.dict("os.environ", {
            "DG_OVERPASS_URL": "https://primary.test/api/interpreter",
            "DG_OVERPASS_FALLBACK_URL": "https://fallback.test/api/interpreter",
        }))

    def mock_transport(self, handler):
        client = httpx.Client
        self.enterContext(patch.object(service.httpx, "Client", side_effect=lambda **kw: client(
            transport=httpx.MockTransport(handler), **kw,
        )))

    def test_coordinates_default_radius_and_geometry(self):
        def respond(request):
            query = request.url.params["data"]
            self.assertIn("around:5000,9.967,76.284", query)
            self.assertIn("out center;", query)
            return httpx.Response(200, json=PAYLOAD)

        with TestClient(app) as client:
            self.mock_transport(respond)
            app.dependency_overrides[require_user] = lambda: "tester"
            self.addCleanup(app.dependency_overrides.pop, require_user)
            result = client.get("/api/intelligence/resources?latitude=9.967&longitude=76.284")
            self.assertEqual(result.status_code, 200)
        items = result.json()["items"]
        self.assertEqual([row["category"] for row in items], ["Hospital", "Mapped emergency shelter", "Clinic"])
        self.assertEqual(items[0]["address"], "Test street, Test city")
        self.assertEqual(items[0]["phone"], "123")
        self.assertTrue(items[1]["url"].endswith("/relation/3"))

    def test_fallback_cache_and_retry_after_across_locations(self):
        calls = []

        def respond(request):
            calls.append(request.url.host)
            if request.url.host == "primary.test":
                return httpx.Response(429, headers={"Retry-After": "120"})
            return httpx.Response(200, json=PAYLOAD)

        self.mock_transport(respond)
        first = service.resources(9.967, 76.284, 5)
        repeat = service.resources(9.967, 76.284, 5)
        service.resources(9.97, 76.27, 2)
        self.assertEqual(calls, ["primary.test", "fallback.test", "fallback.test"])
        self.assertEqual(repeat["fetched_at"], first["fetched_at"])
        self.assertTrue(repeat["cached"])

    def test_stale_after_failed_refresh_and_one_retry(self):
        statuses = iter([200, 503, 504, 502])
        calls = []

        def respond(request):
            status = next(statuses)
            calls.append(status)
            return httpx.Response(status, json=PAYLOAD)

        self.mock_transport(respond)
        first = service.resources(9.967, 76.284, 5)
        key = (9.967, 76.284, 5)
        tick, payload = service._cache[key]
        service._cache[key] = (tick - service.FRESH_SECONDS - 1, payload)
        with patch.object(service.time, "sleep") as backoff:
            stale = service.resources(*key)
            self.assertTrue(service.resources(*key)["stale"])
        self.assertEqual(calls, [200, 503, 504, 502])
        backoff.assert_called_once_with(0.5)
        self.assertTrue(stale["stale"])
        self.assertEqual(stale["fetched_at"], first["fetched_at"])

    def test_bad_requests_are_not_retried(self):
        calls = []
        def respond(request):
            calls.append(request.url.host)
            return httpx.Response(400)

        self.mock_transport(respond)
        self.assertIsNone(service.resources(9.967, 76.284, 5))
        self.assertEqual(calls, ["primary.test", "fallback.test"])

    def test_parallel_identical_queries_share_one_result(self):
        concurrent_start = threading.Barrier(2)
        calls = []
        def respond(request):
            calls.append(request.url.host)
            return httpx.Response(200, json={"elements": []})

        def lookup():
            concurrent_start.wait(timeout=5)
            return service.resources(9.967, 76.284, 5)

        self.mock_transport(respond)
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            one, two = pool.submit(lookup), pool.submit(lookup)
            self.assertEqual(one.result(timeout=5)["items"], [])
            self.assertEqual(two.result(timeout=5)["items"], [])
        self.assertEqual(calls, ["primary.test"])
