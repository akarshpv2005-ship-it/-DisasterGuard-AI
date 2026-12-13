"""Nearby emergency resources from public or configured Overpass providers."""
import logging
import os
import threading
import time
from collections import OrderedDict
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import httpx

from backend.services.hazards import distance_km

LOGGER = logging.getLogger(__name__)
DEFAULT_PRIMARY = "https://maps.vk.com/osm/tools/overpass/api/interpreter"
DEFAULT_FALLBACK = "https://overpass.private.coffee/api/interpreter"
SOUTH_ASIA_FALLBACK = "https://ovp.dresel.systems/api-as/interpreter"
TIMEOUT = httpx.Timeout(15.0, connect=4.0, pool=3.0)
FRESH_SECONDS = 300
STALE_SECONDS = 86400
SOURCE = "? OpenStreetMap contributors via Overpass"
LIMITATION = "OpenStreetMap listings do not confirm official designation, current access, or disaster-time operation."
RETRYABLE = {429, 502, 503, 504}
TAGS = {
    "emergency": {
        "ambulance_station": "Ambulance station", "disaster_response": "Disaster response facility",
        "assembly_point": "Mapped assembly point", "shelter": "Mapped emergency shelter",
    },
    "emergency:social_facility": {"shelter": "Mapped emergency shelter"},
    "evacuation_center": {"yes": "Mapped emergency shelter"},
    "amenity": {
        "hospital": "Hospital", "clinic": "Clinic", "police": "Police station",
        "fire_station": "Fire station", "ambulance_station": "Ambulance station",
    },
    "healthcare": {"hospital": "Hospital", "clinic": "Clinic"},
}

_cache = OrderedDict()
_failed = OrderedDict()
_cooldowns = {}
_guard = threading.Lock()
_lookup_locks = [threading.Lock() for _ in range(32)]
_upstream_slots = threading.BoundedSemaphore(2)


def _query(latitude, longitude, radius):
    filters = []
    for key, categories in TAGS.items():
        values = "|".join(categories)
        filters.append(f'nwr(around:{radius * 1000},{latitude},{longitude})["{key}"~"^({values})$"];')
    return f"[out:json][timeout:10];({''.join(filters)});out center;"


def _parse(payload):
    if not isinstance(payload, dict) or payload.get("remark") or not isinstance(payload.get("elements"), list):
        raise ValueError("Incomplete or invalid Overpass response")
    records = {}
    for item in payload["elements"]:
        kind, identifier = item.get("type"), item.get("id")
        if kind not in {"node", "way", "relation"} or not isinstance(identifier, int):
            continue
        point = item if kind == "node" else item.get("center", {})
        lat, lon = point.get("lat"), point.get("lon")
        if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
            continue
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        tags = item.get("tags", {})
        category = next((choices[tags[key]] for key, choices in TAGS.items()
                         if tags.get(key) in choices), None)
        if category is None:
            continue
        name = tags.get("name") or tags.get("name:en") or tags.get("official_name")
        city = tags.get("addr:city") or tags.get("addr:town") or tags.get("addr:village")
        address = tags.get("addr:full") or ", ".join(filter(None, [
            " ".join(filter(None, [tags.get("addr:housenumber"), tags.get("addr:street")])),
            tags.get("addr:suburb"), city, tags.get("addr:postcode"),
        ]))
        records[kind, identifier] = {
            "name": name or f"Unnamed {category.lower()}",
            "category": category,
            "latitude": lat,
            "longitude": lon,
            "phone": tags.get("emergency:phone") or tags.get("contact:phone") or tags.get("phone"),
            "address": address,
            "url": f"https://www.openstreetmap.org/{kind}/{identifier}",
            "verification": LIMITATION,
        }
    return list(records.values())


def _retry_seconds(header):
    if not header:
        return None
    try:
        return max(0, int(header))
    except ValueError:
        try:
            return max(0, parsedate_to_datetime(header).timestamp() - time.time())
        except (ValueError, TypeError, OverflowError):
            return None


def _fetch(key):
    latitude, longitude, _ = key
    # Use the verified Asia extract for South Asian lookups. Elsewhere use a global fallback.
    fallback = SOUTH_ASIA_FALLBACK if 5 <= latitude <= 38 and 60 <= longitude <= 100 else DEFAULT_FALLBACK
    providers = tuple(dict.fromkeys(filter(None, [
        os.getenv("DG_OVERPASS_URL", DEFAULT_PRIMARY).strip(),
        os.getenv("DG_OVERPASS_FALLBACK_URL", fallback).strip(),
    ])))
    if not providers:
        return None
    query = _query(*key)
    pending = list(providers)
    with httpx.Client(timeout=TIMEOUT, headers={"User-Agent": "DisasterGuardAI/1.0 (nearby resource lookup)"}) as client:
        for attempt in range(2):
            retry = []
            for provider in pending:
                host = httpx.URL(provider).host
                with _upstream_slots:
                    with _guard:
                        if _cooldowns.get(host, 0) > time.monotonic():
                            continue
                    try:
                        response = client.get(provider, params={"data": query})
                        response.raise_for_status()
                        payload = response.json()
                        records = _parse(payload)
                        LOGGER.info("Overpass %s HTTP 200, %s km radius, %s facilities", host, key[2], len(records))
                        return {
                            "records": records, "provider": host,
                            "fetched_at": datetime.now(timezone.utc).isoformat(),
                            "osm_updated_at": payload.get("osm3s", {}).get("timestamp_osm_base"),
                        }
                    except httpx.HTTPStatusError as exc:
                        status = exc.response.status_code
                        LOGGER.warning("Overpass %s HTTP %s, %s km radius", host, status, key[2])
                        delay = _retry_seconds(exc.response.headers.get("Retry-After"))
                        if status == 429 or (status in RETRYABLE and delay is not None):
                            with _guard:
                                until = time.monotonic() + max(1, delay if delay is not None else 60)
                                _cooldowns[host] = max(_cooldowns.get(host, 0), until)
                        elif status in RETRYABLE:
                            retry.append(provider)
                    except (httpx.TimeoutException, httpx.NetworkError, httpx.RemoteProtocolError) as exc:
                        LOGGER.warning("Overpass %s %s, %s km radius", host, type(exc).__name__, key[2])
                        retry.append(provider)
                    except (httpx.HTTPError, ValueError, TypeError, AttributeError) as exc:
                        LOGGER.warning("Overpass %s unusable response: %s", host, type(exc).__name__)
            if not retry or attempt:
                break
            time.sleep(0.5 * 2 ** attempt)
            # At most one retry after the primary and fallback attempts.
            pending = retry[-1:]
    return None


def resources(latitude, longitude, radius):
    # Cache at roughly metre precision and compute distance from the original point.
    key = (round(latitude, 5), round(longitude, 5), radius)
    with _lookup_locks[hash(key) % len(_lookup_locks)]:
        now = time.monotonic()
        with _guard:
            entry = _cache.get(key)
            if entry:
                _cache.move_to_end(key)
            failure = _failed.get(key)
        age = now - entry[0] if entry else float("inf")
        cached = age < FRESH_SECONDS
        stale = False
        result = entry[1] if cached else None
        if not cached:
            if failure is None or now - failure >= 30:
                result = _fetch(key)
                with _guard:
                    if result is not None:
                        _cache[key] = (time.monotonic(), result)
                        _cache.move_to_end(key)
                        _failed.pop(key, None)
                        if len(_cache) > 128:
                            _cache.popitem(last=False)
                    else:
                        _failed[key] = time.monotonic()
                        _failed.move_to_end(key)
                        if len(_failed) > 128:
                            _failed.popitem(last=False)
            if result is None and age < STALE_SECONDS:
                result, stale, cached = entry[1], True, True
    if result is None:
        return None
    items = []
    for record in result["records"]:
        distance = distance_km(latitude, longitude, record["latitude"], record["longitude"])
        if distance <= radius:
            items.append((distance, record))
    items.sort(key=lambda item: item[0])
    return {
        "items": [dict(record, distance_km=round(distance, 2)) for distance, record in items],
        "source": SOURCE,
        "limitation": LIMITATION,
        "provider": result["provider"],
        "fetched_at": result["fetched_at"],
        "osm_updated_at": result["osm_updated_at"],
        "cached": cached,
        "stale": stale,
        "radius_km": radius,
    }
