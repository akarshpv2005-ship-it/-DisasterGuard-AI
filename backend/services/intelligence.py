"""Source-backed resources, historical records, and incident summaries."""

import csv
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from backend.services.disaster_knowledge import DISASTER_GUIDES

DATASETS = Path(__file__).resolve().parents[2] / "datasets"


@lru_cache(maxsize=1)
def historical_records():
    records = []
    for kind, filename in (
        ("earthquake", "earthquake/earthquake.csv"),
        ("cyclone", "processed/cyclone_cleaned.csv"),
    ):
        seen = set()
        with (DATASETS / filename).open(encoding="utf-8-sig", newline="") as source:
            for row in csv.DictReader(source):
                if kind == "earthquake":
                    if row["type"] != "earthquake":
                        continue
                    identifier, title, date = row["id"], row["place"], row["time"]
                    lat, lon, magnitude = row["latitude"], row["longitude"], row["mag"]
                    provider = "USGS catalog snapshot"
                    link = f"https://earthquake.usgs.gov/earthquakes/eventpage/{identifier}"
                else:
                    identifier, title, date = row["SID"], row["NAME"], row["ISO_TIME"]
                    lat, lon, magnitude = row["LAT"], row["LON"], ""
                    provider = "NOAA IBTrACS North Indian Ocean snapshot"
                    link = "https://www.ncei.noaa.gov/products/international-best-track-archive"
                if identifier in seen or not date or not lat or not lon:
                    continue
                seen.add(identifier)
                records.append({
                    "id": identifier, "type": kind, "title": title or kind, "date": date,
                    "latitude": float(lat), "longitude": float(lon),
                    "severity": f"Magnitude {magnitude}" if magnitude else None,
                    "magnitude": float(magnitude) if magnitude else None,
                    "source": provider, "link": link,
                })
    return sorted(records, key=lambda record: record["date"], reverse=True)


def incident_summary(event):
    guide = DISASTER_GUIDES.get(event["type"], {})
    return {
        "summary": (
            f"{event['source']} reported {event['title']} at "
            f"{event['latitude']:.4f}, {event['longitude']:.4f}. "
            f"Event time: {event.get('date') or 'unavailable'}. "
            f"Reported severity: {event.get('severity') or 'unavailable'}."
        ),
        "risks": guide.get("explanation", ""),
        "precautions": guide.get("immediate", ()),
        "guidance_sources": guide.get("official_sources", ""),
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "affected_area": None, "exposed_population": None, "confirmed_affected_population": None,
        "method": "Rule-based summary of the selected record.",
    }
