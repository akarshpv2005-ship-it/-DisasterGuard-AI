from __future__ import annotations

import asyncio
import math
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from backend.services.disaster_knowledge import DISASTER_GUIDES

USGS_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"
GDACS_URL = "https://www.gdacs.org/xml/rss.xml"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
HAZARD_TYPES = ("cyclone", "earthquake", "flood", "wildfire", "landslide", "tsunami")


def distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return great-circle distance between two coordinates."""
    radius = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    return radius * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].split(":")[-1].lower()


def _child_text(element: ET.Element, *names: str) -> str | None:
    wanted = {name.lower() for name in names}
    for child in element.iter():
        if _local_name(child.tag) in wanted and child.text:
            text = child.text.strip()
            if text:
                return text
    return None


def _event_type(item: ET.Element) -> str | None:
    value = _child_text(item, "eventtype", "event_type")
    if not value:
        return None
    value = value.strip().lower()
    mappings = {
        "tc": "cyclone",
        "cyclone": "cyclone",
        "hurricane": "cyclone",
        "typhoon": "cyclone",
        "eq": "earthquake",
        "earthquake": "earthquake",
        "fl": "flood",
        "flood": "flood",
        "wf": "wildfire",
        "wildfire": "wildfire",
        "fire": "wildfire",
        "ls": "landslide",
        "landslide": "landslide",
        "ts": "tsunami",
        "tsunami": "tsunami",
    }
    return mappings.get(value)


def weather_description(code: int) -> str:
    if code == 0:
        return "Clear sky"
    if code == 1:
        return "Mainly clear"
    if code == 2:
        return "Partly cloudy"
    if code == 3:
        return "Overcast"
    if code in {45, 48}:
        return "Fog"
    if code in {51, 53, 55}:
        return "Drizzle"
    if code in {56, 57}:
        return "Freezing drizzle"
    if code in {61, 63, 65}:
        return "Rain"
    if code in {66, 67}:
        return "Freezing rain"
    if code in {71, 73, 75, 77}:
        return "Snow"
    if code in {80, 81, 82}:
        return "Rain showers"
    if code in {85, 86}:
        return "Snow showers"
    if code == 95:
        return "Thunderstorm"
    if code in {96, 99}:
        return "Thunderstorm with hail"
    return "Conditions unavailable"


def parse_gdacs(xml_text: str, latitude: float, longitude: float) -> list[dict[str, Any]]:
    root = ET.fromstring(xml_text)
    alerts: list[dict[str, Any]] = []
    for item in root.iter():
        if _local_name(item.tag) != "item":
            continue
        point = _child_text(item, "point")
        distance = None
        alert_lat = None
        alert_lon = None
        if point:
            coordinates = point.split()
            if len(coordinates) >= 2:
                try:
                    alert_lat, alert_lon = float(coordinates[0]), float(coordinates[1])
                    distance = distance_km(latitude, longitude, alert_lat, alert_lon)
                except ValueError:
                    distance = None
        alerts.append(
            {
                "type": _event_type(item),
                "title": _child_text(item, "title") or "GDACS event",
                "link": _child_text(item, "link"),
                "alert_level": _child_text(item, "alertlevel", "alert_level"),
                "published": _child_text(item, "pubdate", "date"),
                "latitude": alert_lat if point and distance is not None else None,
                "longitude": alert_lon if point and distance is not None else None,
                "distance_km": round(distance, 1) if distance is not None else None,
            }
        )
    return alerts


async def fetch_weather(client: httpx.AsyncClient, latitude: float, longitude: float) -> dict[str, Any]:
    response = await client.get(
        WEATHER_URL,
        params={
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,apparent_temperature,relative_humidity_2m,precipitation,wind_speed_10m,wind_gusts_10m,wind_direction_10m,cloud_cover,weather_code,is_day",
            "hourly": "precipitation,precipitation_probability,wind_gusts_10m,temperature_2m,relative_humidity_2m",
            "forecast_days": 2,
            "timezone": "auto",
        },
    )
    response.raise_for_status()
    payload = response.json()
    current = payload["current"]
    hourly = payload["hourly"]
    hourly_times = hourly.get("time", [])
    hourly_precipitation = hourly.get("precipitation", [])
    hourly_probability = hourly.get("precipitation_probability", [])
    hourly_gusts = hourly.get("wind_gusts_10m", [])
    hourly_temperatures = hourly.get("temperature_2m", [])
    hourly_humidity = hourly.get("relative_humidity_2m", [])

    current_time = current.get("time")
    upcoming_indexes = [
        index for index, hour in enumerate(hourly_times)
        if current_time and hour >= current_time
    ][:24]

    def upcoming(series):
        return [series[index] if index < len(series) else None for index in upcoming_indexes]

    next_hours = []
    for index in upcoming_indexes[:6]:
        precipitation_value = (
            hourly_precipitation[index]
            if index < len(hourly_precipitation)
            else None
        )
        probability_value = (
            hourly_probability[index]
            if index < len(hourly_probability)
            else None
        )
        next_hours.append(
            {
                "time": hourly_times[index],
                "precipitation_mm": precipitation_value,
                "precipitation_probability_percent": probability_value,
            }
        )
    precipitation = upcoming(hourly_precipitation)
    precipitation_probability = [
        value for value in upcoming(hourly_probability) if value is not None
    ]
    forecast_precipitation = [
        item["precipitation_mm"]
        for item in next_hours
        if item["precipitation_mm"] is not None
    ]
    forecast_probability = [
        item["precipitation_probability_percent"]
        for item in next_hours
        if item["precipitation_probability_percent"] is not None
    ]
    return {
        "current": {
            "temperature_c": current["temperature_2m"],
            "apparent_temperature_c": current.get("apparent_temperature", current["temperature_2m"]),
            "relative_humidity_percent": current["relative_humidity_2m"],
            "precipitation_mm": current["precipitation"],
            "wind_speed_kmh": current["wind_speed_10m"],
            "wind_gusts_kmh": current["wind_gusts_10m"],
            "wind_direction_degrees": current.get("wind_direction_10m"),
            "cloud_cover_percent": current.get("cloud_cover"),
            "weather_code": current.get("weather_code"),
            "condition": weather_description(current["weather_code"])
            if current.get("weather_code") is not None
            else "Conditions unavailable",
            "is_day": current.get("is_day") == 1,
            "observed_at": current.get("time"),
        },
        "next_24_hours": {
            "precipitation_mm": (
                round(sum(value for value in precipitation if value is not None), 1)
                if len(precipitation) == 24 and all(value is not None for value in precipitation)
                else None
            ),
            "max_precipitation_probability_percent": (
                max(precipitation_probability) if precipitation_probability else None
            ),
            "max_wind_gusts_kmh": max(
                (value for value in upcoming(hourly_gusts) if value is not None),
                default=None,
            ),
            "max_temperature_c": max(
                (value for value in upcoming(hourly_temperatures) if value is not None),
                default=current.get("temperature_2m"),
            ),
            "min_relative_humidity_percent": min(
                (value for value in upcoming(hourly_humidity) if value is not None),
                default=current.get("relative_humidity_2m"),
            ),
        },
        "next_6_hours": {
            "precipitation_mm": (
                round(sum(forecast_precipitation), 1)
                if forecast_precipitation
                else None
            ),
            "max_precipitation_probability_percent": (
                max(forecast_probability) if forecast_probability else None
            ),
            "hourly": next_hours,
        },
        "timezone": payload.get("timezone"),
    }


async def fetch_earthquakes(
    client: httpx.AsyncClient,
    latitude: float,
    longitude: float,
    radius_km: int,
) -> list[dict[str, Any]]:
    start_time = (datetime.now(timezone.utc) - timedelta(hours=24)).isoformat()
    response = await client.get(
        USGS_URL,
        params={
            "format": "geojson",
            "starttime": start_time,
            "latitude": latitude,
            "longitude": longitude,
            "maxradiuskm": radius_km,
            "minmagnitude": 2.5,
            "orderby": "magnitude",
            "limit": 100,
        },
    )
    response.raise_for_status()
    features = response.json().get("features", [])
    events = []
    for feature in features:
        properties = feature.get("properties", {})
        coordinates = feature.get("geometry", {}).get("coordinates", [])
        if len(coordinates) < 2:
            continue
        event_lat, event_lon = coordinates[1], coordinates[0]
        events.append(
            {
                "id": feature.get("id"),
                "title": properties.get("title"),
                "magnitude": properties.get("mag"),
                "time": (
                    datetime.fromtimestamp(properties["time"] / 1000, timezone.utc).isoformat()
                    if properties.get("time") is not None
                    else None
                ),
                "tsunami_flag": properties.get("tsunami") == 1,
                "latitude": event_lat,
                "longitude": event_lon,
                "distance_km": round(distance_km(latitude, longitude, event_lat, event_lon), 1),
                "url": properties.get("url"),
            }
        )
    return events


async def fetch_gdacs(client: httpx.AsyncClient, latitude: float, longitude: float) -> list[dict[str, Any]]:
    response = await client.get(GDACS_URL)
    response.raise_for_status()
    return parse_gdacs(response.text, latitude, longitude)


def _level_for_alert(alert: dict[str, Any]) -> str | None:
    level = str(alert.get("alert_level") or "").lower()
    if "red" in level:
        return "high"
    if "orange" in level:
        return "elevated"
    if "green" in level:
        return "watch"
    return None


def build_hazards(
    weather: dict[str, Any] | None,
    earthquakes: list[dict[str, Any]] | None,
    gdacs_alerts: list[dict[str, Any]] | None,
    radius_km: int,
) -> list[dict[str, Any]]:
    weather_available = weather is not None
    earthquake_available = earthquakes is not None
    gdacs_available = gdacs_alerts is not None

    nearby_alerts = [
        alert
        for alert in gdacs_alerts or []
        if alert.get("type") in HAZARD_TYPES
        and alert.get("distance_km") is not None
        and alert["distance_km"] <= radius_km
    ]

    def card(hazard: str, level: str, summary: str, evidence: list[str], source: str) -> dict[str, Any]:
        guide = DISASTER_GUIDES.get(hazard, {})
        return {
            "type": hazard,
            "level": level,
            "summary": summary,
            "evidence": evidence,
            "source": source,
            "precautions": guide.get("immediate", ()),
            "guidance_sources": guide.get("official_sources"),
            "is_forecast": hazard in {"cyclone", "flood", "wildfire", "landslide"},
        }

    def weather_screen(hazard: str, level: str, summary: str, evidence: list[str]) -> dict[str, Any]:
        if not weather_available or level == "unknown":
            return card(hazard, "unknown", "Weather data is currently unavailable.", [], "Open-Meteo")
        return card(hazard, level, summary, evidence, "Open-Meteo forecast screening")

    def include_gdacs_signal(hazard_card: dict[str, Any]) -> dict[str, Any]:
        matches = [alert for alert in nearby_alerts if alert["type"] == hazard_card["type"]]
        if not matches:
            return hazard_card
        severity = ("unknown", "low", "watch", "elevated", "high")
        for alert in matches:
            alert_level = _level_for_alert(alert) or "watch"
            if severity.index(alert_level) > severity.index(hazard_card["level"]):
                hazard_card["level"] = alert_level
            hazard_card["evidence"].append(f"GDACS: {alert['title']}")
        hazard_card["summary"] = f"Nearby GDACS {hazard_card['type']} report(s) detected."
        if "GDACS" not in hazard_card["source"]:
            hazard_card["source"] += " + GDACS"
        return hazard_card

    rain = weather["next_24_hours"]["precipitation_mm"] if weather else 0
    gust = weather["next_24_hours"]["max_wind_gusts_kmh"] if weather else 0
    hot = weather["next_24_hours"]["max_temperature_c"] if weather else 0
    humidity = weather["next_24_hours"]["min_relative_humidity_percent"] if weather else 100
    precipitation_probability = (
        weather["next_24_hours"]["max_precipitation_probability_percent"] if weather else 0
    )

    if weather_available:
        cyclone_level = "unknown" if gust is None else "high" if gust >= 120 else "elevated" if gust >= 75 else "watch" if gust >= 45 else "low"
        cyclone_summary = (
            "Forecast gusts unavailable." if gust is None
            else "Strong forecast gusts detected." if cyclone_level != "low"
            else "No high-wind signal in the forecast."
        )
        cyclone_evidence = [f"Maximum forecast gust: {gust:g} km/h"] if gust is not None else []
    else:
        cyclone_level, cyclone_summary, cyclone_evidence = "unknown", "Weather data is currently unavailable.", []
    hazards = [
        include_gdacs_signal(
            card("cyclone", cyclone_level, cyclone_summary, cyclone_evidence, "Open-Meteo forecast screening")
        )
    ]

    if earthquake_available:
        strongest = max(earthquakes or [], key=lambda event: event.get("magnitude") or 0, default=None)
        magnitude = strongest.get("magnitude") if strongest else None
        earthquake_level = (
            "high" if magnitude is not None and magnitude >= 5
            else "elevated" if magnitude is not None and magnitude >= 4
            else "watch" if magnitude is not None
            else "low"
        )
        earthquake_summary = (
            f"{len(earthquakes or [])} earthquake(s) recorded within {radius_km} km in the last 24 hours."
            if earthquakes
            else f"No magnitude 2.5+ earthquakes found within {radius_km} km in the last 24 hours."
        )
        earthquake_evidence = (
            [f"Strongest nearby event: M{magnitude:g} at {strongest['distance_km']:g} km"]
            if magnitude is not None
            else []
        )
        earthquake_card = card("earthquake", earthquake_level, earthquake_summary, earthquake_evidence, "USGS")
    else:
        earthquake_card = card("earthquake", "unknown", "USGS data is currently unavailable.", [], "USGS")
    hazards.append(include_gdacs_signal(earthquake_card))

    flood_level = "unknown" if rain is None else "high" if rain >= 100 else "elevated" if rain >= 50 else "watch" if rain >= 25 else "low"
    rain_evidence = [f"Forecast precipitation: {rain:g} mm / 24 h"] if rain is not None else []
    probability_evidence = (
        [f"Peak precipitation probability: {precipitation_probability:g}%"]
        if precipitation_probability is not None else []
    )
    hazards.append(
        include_gdacs_signal(
            weather_screen(
                "flood",
                flood_level,
                "Heavy forecast rainfall may increase local flood potential."
                if flood_level != "low"
                else "No heavy-rainfall signal in the next 24-hour forecast.",
                rain_evidence + probability_evidence,
            )
        )
    )

    fire_level = (
        "unknown" if None in (hot, humidity, rain, gust)
        else "high" if hot >= 35 and humidity <= 25 and rain < 2 and gust >= 20
        else "elevated" if hot >= 30 and humidity <= 35 and rain < 5
        else "watch" if hot >= 28 and humidity <= 45 and rain < 10
        else "low"
    )
    hazards.append(
        include_gdacs_signal(
            weather_screen(
                "wildfire",
                fire_level,
                "Hot, dry forecast conditions can favor fire spread; this is not a fire detection."
                if fire_level != "low"
                else "No strong hot-and-dry weather signal in the forecast.",
                [f"Maximum temperature: {hot:g} °C", f"Minimum humidity: {humidity:g}%", *rain_evidence]
                if fire_level != "unknown" else [],
            )
        )
    )

    landslide_level = "unknown" if rain is None else "high" if rain >= 100 else "elevated" if rain >= 60 else "watch" if rain >= 30 else "low"
    hazards.append(
        include_gdacs_signal(
            weather_screen(
                "landslide",
                landslide_level,
                "Heavy forecast rainfall can raise landslide concern in susceptible terrain."
                if landslide_level != "low"
                else "No heavy-rainfall signal; local terrain and soil are not assessed.",
                rain_evidence,
            )
        )
    )

    tsunami_events = [event for event in earthquakes or [] if event.get("tsunami_flag")]
    tsunami_alerts = [alert for alert in nearby_alerts if alert["type"] == "tsunami"]
    if tsunami_events or tsunami_alerts:
        evidence = [f"USGS event: {event['title']}" for event in tsunami_events[:2]]
        evidence.extend(f"GDACS: {alert['title']}" for alert in tsunami_alerts[:2])
        hazards.append(
            card("tsunami", "elevated", "A source has flagged a possible tsunami-related event; check official warnings.", evidence, "USGS + GDACS")
        )
    elif not earthquake_available or not gdacs_available:
        hazards.append(card("tsunami", "unknown", "One or more tsunami event feeds are unavailable.", [], "USGS + GDACS"))
    else:
        hazards.append(
            card("tsunami", "low", "No tsunami-flagged event found in the monitored feeds; this is not an all-clear.", [], "USGS + GDACS")
        )
    return hazards


async def get_monitor(latitude: float, longitude: float, radius_km: int) -> dict[str, Any]:
    headers = {"User-Agent": "DisasterGuardAI/1.0 (public hazard monitoring)"}
    async with httpx.AsyncClient(timeout=15.0, headers=headers) as client:
        results = await asyncio.gather(
            fetch_weather(client, latitude, longitude),
            fetch_earthquakes(client, latitude, longitude, radius_km),
            fetch_gdacs(client, latitude, longitude),
            return_exceptions=True,
        )

    weather, earthquakes, gdacs_alerts = results
    sources: dict[str, dict[str, Any]] = {}
    source_results = {
        "Open-Meteo": weather,
        "USGS": earthquakes,
        "GDACS": gdacs_alerts,
    }
    for name, result in source_results.items():
        if isinstance(result, Exception):
            sources[name] = {"available": False, "error": "Source request failed; try again later."}
        else:
            sources[name] = {"available": True}

    weather_data = weather if isinstance(weather, dict) else None
    earthquake_data = earthquakes if isinstance(earthquakes, list) else None
    gdacs_data = gdacs_alerts if isinstance(gdacs_alerts, list) else None
    relevant_alerts = [
        alert
        for alert in gdacs_data or []
        if alert.get("distance_km") is not None and alert["distance_km"] <= radius_km
    ]
    nearby_earthquakes = [
        event
        for event in earthquake_data or []
        if event.get("distance_km") is not None and event["distance_km"] <= radius_km
    ]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "location": {"latitude": latitude, "longitude": longitude, "radius_km": radius_km},
        "weather": weather_data,
        "earthquakes": earthquake_data or [],
        "alerts": relevant_alerts,
        "nearby_reports": [
            *[
                {
                    "type": alert.get("type") or "disaster",
                    "title": alert["title"],
                    "link": alert.get("link"),
                    "published": alert.get("published"),
                    "distance_km": alert["distance_km"],
                    "alert_level": alert.get("alert_level"),
                    "source": "GDACS",
                }
                for alert in relevant_alerts
            ],
            *[
                {
                    "type": "earthquake",
                    "title": event.get("title") or "Nearby earthquake",
                    "link": event.get("url"),
                    "published": event.get("time"),
                    "distance_km": event["distance_km"],
                    "alert_level": None,
                    "source": "USGS",
                    "magnitude": event.get("magnitude"),
                }
                for event in nearby_earthquakes
            ],
        ],
        "hazards": build_hazards(weather_data, earthquake_data, gdacs_data, radius_km),
        "sources": sources,
        "notice": (
            "Screening information only—not an official warning or a validated six-hazard AI forecast. "
            "Follow local emergency authorities."
        ),
    }
