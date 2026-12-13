import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from backend.services.hazards import (
    HAZARD_TYPES,
    build_hazards,
    distance_km,
    get_monitor,
    parse_gdacs,
    weather_description,
)


class HazardServiceTests(unittest.TestCase):
    def test_distance_is_great_circle_distance(self):
        self.assertAlmostEqual(distance_km(0, 0, 0, 1), 111.2, delta=0.2)

    def test_weather_codes_are_described(self):
        self.assertEqual(weather_description(0), "Clear sky")
        self.assertEqual(weather_description(61), "Rain")
        self.assertEqual(weather_description(95), "Thunderstorm")
        self.assertEqual(weather_description(999), "Conditions unavailable")

    def test_monitor_returns_six_hazard_types_and_evidence(self):
        weather = {
            "current": {},
            "next_24_hours": {
                "precipitation_mm": 75,
                "max_precipitation_probability_percent": 90,
                "max_wind_gusts_kmh": 80,
                "max_temperature_c": 32,
                "min_relative_humidity_percent": 30,
            },
        }
        earthquakes = [
            {"magnitude": 4.3, "distance_km": 40, "tsunami_flag": False, "title": "M4.3 event"}
        ]
        alerts = [
            {"type": "cyclone", "distance_km": 100, "alert_level": "Orange", "title": "Storm"},
            {"type": "flood", "distance_km": 80, "alert_level": "Red", "title": "Flood report"},
        ]

        hazards = build_hazards(weather, earthquakes, alerts, radius_km=250)

        self.assertEqual([hazard["type"] for hazard in hazards], list(HAZARD_TYPES))
        self.assertEqual(next(h for h in hazards if h["type"] == "earthquake")["level"], "elevated")
        self.assertEqual(next(h for h in hazards if h["type"] == "flood")["level"], "high")
        self.assertEqual(next(h for h in hazards if h["type"] == "cyclone")["level"], "elevated")
        self.assertTrue(all(hazard["evidence"] for hazard in hazards[:5]))

    def test_unavailable_weather_does_not_claim_low_weather_hazard_risk(self):
        hazards = build_hazards(None, None, None, radius_km=250)
        weather_hazards = {"cyclone", "flood", "wildfire", "landslide"}

        self.assertTrue(
            all(hazard["level"] == "unknown" for hazard in hazards if hazard["type"] in weather_hazards)
        )
        self.assertEqual(next(h for h in hazards if h["type"] == "earthquake")["level"], "unknown")
        self.assertEqual(next(h for h in hazards if h["type"] == "tsunami")["level"], "unknown")

    def test_partial_tsunami_feeds_are_not_reported_as_low_risk(self):
        weather = {
            "current": {},
            "next_24_hours": {
                "precipitation_mm": 0,
                "max_precipitation_probability_percent": 0,
                "max_wind_gusts_kmh": 0,
                "max_temperature_c": 20,
                "min_relative_humidity_percent": 80,
            },
        }

        hazards = build_hazards(weather, None, [], radius_km=250)

        self.assertEqual(next(h for h in hazards if h["type"] == "tsunami")["level"], "unknown")

    def test_gdacs_events_are_parsed_and_located(self):
        document = """<?xml version="1.0"?>
        <rss xmlns:gdacs="urn:gdacs" xmlns:georss="urn:georss"><channel><item>
          <title>Regional flood alert</title><link>https://example.com/event</link>
          <gdacs:eventtype>FL</gdacs:eventtype><gdacs:alertlevel>Orange</gdacs:alertlevel>
          <georss:point>28.6 77.2</georss:point>
        </item></channel></rss>"""

        alerts = parse_gdacs(document, 28.6, 77.2)

        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["type"], "flood")
        self.assertEqual(alerts[0]["alert_level"], "Orange")
        self.assertEqual(alerts[0]["distance_km"], 0)
        self.assertEqual(alerts[0]["link"], "https://example.com/event")

    def test_gdacs_wildfire_coordinates_are_not_shadowed_by_geo_point(self):
        document = """<?xml version="1.0"?>
        <rss xmlns:gdacs="urn:gdacs" xmlns:geo="urn:geo" xmlns:georss="urn:georss">
          <channel><item>
            <title>Forest fire notification</title>
            <gdacs:eventtype>WF</gdacs:eventtype>
            <geo:Point>
              <geo:lat>-19.259009293368376</geo:lat>
              <geo:long>123.84303846266758</geo:long>
            </geo:Point>
            <georss:point>-19.259009293368376 123.84303846266758</georss:point>
          </item></channel>
        </rss>"""

        alerts = parse_gdacs(document, -19.259009293368376, 123.84303846266758)

        self.assertEqual(alerts[0]["type"], "wildfire")
        self.assertEqual(alerts[0]["latitude"], -19.259009293368376)
        self.assertEqual(alerts[0]["longitude"], 123.84303846266758)
        self.assertEqual(alerts[0]["distance_km"], 0)

    def test_monitor_returns_only_nearby_disaster_news_items(self):
        weather = {
            "current": {
                "temperature_c": 24,
                "apparent_temperature_c": 25,
                "relative_humidity_percent": 60,
                "precipitation_mm": 0,
                "wind_speed_kmh": 10,
                "wind_gusts_kmh": 15,
                "weather_code": 1,
                "condition": "Mainly clear",
                "is_day": True,
                "observed_at": "2026-11-07T10:00",
            },
            "next_24_hours": {
                "precipitation_mm": 0,
                "max_precipitation_probability_percent": 0,
                "max_wind_gusts_kmh": 15,
                "max_temperature_c": 25,
                "min_relative_humidity_percent": 50,
            },
        }
        earthquakes = [
            {"title": "Nearby M3.1 earthquake", "url": "https://earthquake.usgs.gov/example", "time": "2026-11-07T10:00:00+00:00", "distance_km": 50, "magnitude": 3.1, "tsunami_flag": False},
            {"title": "Distant M4.0 earthquake", "url": "https://earthquake.usgs.gov/example2", "time": "2026-11-07T09:00:00+00:00", "distance_km": 500, "magnitude": 4.0, "tsunami_flag": False},
        ]
        alerts = [
            {"type": "flood", "title": "Nearby flood alert", "link": "https://gdacs.org/report", "published": "2026-11-07T08:00:00Z", "distance_km": 100, "alert_level": "Orange"},
            {"type": "cyclone", "title": "Distant cyclone", "link": "https://gdacs.org/cyclone", "published": "2026-11-07T07:00:00Z", "distance_km": 700, "alert_level": "Green"},
        ]

        with (
            patch("backend.services.hazards.fetch_weather", new=AsyncMock(return_value=weather)),
            patch("backend.services.hazards.fetch_earthquakes", new=AsyncMock(return_value=earthquakes)),
            patch("backend.services.hazards.fetch_gdacs", new=AsyncMock(return_value=alerts)),
        ):
            result = asyncio.run(get_monitor(28.6, 77.2, 250))

        self.assertEqual(result["weather"]["current"]["condition"], "Mainly clear")
        self.assertEqual(len(result["nearby_reports"]), 2)
        self.assertEqual({report["source"] for report in result["nearby_reports"]}, {"GDACS", "USGS"})
        self.assertEqual(len(result["alerts"]), 1)


if __name__ == "__main__":
    unittest.main()
