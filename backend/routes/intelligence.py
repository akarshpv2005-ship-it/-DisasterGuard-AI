from collections import Counter
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from backend.auth import require_user
from backend.services.hazards import distance_km
from backend.services.emergency_resources import resources
from backend.services.intelligence import historical_records, incident_summary

router = APIRouter(prefix="/api/intelligence", dependencies=[Depends(require_user)])


@router.get("/resources")
def nearby_resources(
    latitude: float = Query(ge=-90, le=90),
    longitude: float = Query(ge=-180, le=180),
    radius: int = Query(5, ge=1, le=25),
):
    result = resources(latitude, longitude, radius)
    if result is None:
        raise HTTPException(
            503, "Nearby resources could not be loaded from OpenStreetMap, and no cached results are available. Try again shortly or search a smaller radius.",
            headers={"Retry-After": "30"},
        )
    return result


@router.get("/history")
def history(
    category: str = Query("", max_length=30),
    search: str = Query("", max_length=100),
    start: date | None = None,
    end: date | None = None,
    latitude: float | None = Query(None, ge=-90, le=90),
    longitude: float | None = Query(None, ge=-180, le=180),
    radius: int = Query(250, ge=25, le=1000),
    offset: int = Query(0, ge=0),
):
    if (latitude is None) != (longitude is None) or (start and end and start > end):
        raise HTTPException(422, "Provide both coordinates and an ordered date range.")
    try:
        rows = historical_records()
    except OSError as exc:
        raise HTTPException(503, "Historical datasets are unavailable.") from exc
    filtered = [
        row for row in rows
        if (not category or row["type"] == category)
        and (not search or search.casefold() in row["title"].casefold())
        and (not start or row["date"][:10] >= start.isoformat())
        and (not end or row["date"][:10] <= end.isoformat())
        and (latitude is None or distance_km(latitude, longitude, row["latitude"], row["longitude"]) <= radius)
    ]
    return {
        "items": filtered[offset:offset + 50], "total": len(filtered),
        "categories": Counter(row["type"] for row in filtered),
        "months": Counter(row["date"][:7] for row in filtered),
        "years": Counter(row["date"][:4] for row in filtered),
        "magnitudes": Counter(
            str(int(row["magnitude"])) if row["magnitude"] is not None else "Unavailable"
            for row in filtered
        ),
        "coverage": (
            "Bundled USGS and NOAA IBTrACS snapshots. Frequencies describe the supplied records "
            "only. Each cyclone uses the first available track point."
        ),
    }


class Incident(BaseModel):
    title: str = Field(min_length=1, max_length=500)
    type: str = Field(max_length=40)
    source: str = Field(min_length=1, max_length=100)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    date: str | None = Field(None, max_length=100)
    severity: str | None = Field(None, max_length=100)


@router.post("/incident-summary")
def summarize(event: Incident):
    return incident_summary(event.model_dump())
