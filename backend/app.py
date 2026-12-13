import logging
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import httpx
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, RedirectResponse, Response

from backend.routes.chatbot import router as chatbot_router
from backend.routes.intelligence import router as intelligence_router
from backend.routes.response import router as response_router
from backend.services.hazards import fetch_gdacs, get_monitor
from backend.auth import current_user, require_user, router as auth_router

ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT_DIR / "frontend"
LIVE_EVENT_AGE = timedelta(days=5)
LOGGER = logging.getLogger(__name__)

# GeoNames entries 1273874 and 1282028 for the dashboard's example searches.
KOCHI = {"name": "Kochi, Kerala, India", "latitude": 9.93988, "longitude": 76.26022}
MALDIVES = {"name": "Maldives", "latitude": 3.2, "longitude": 73.0}

app = FastAPI(
    title="DisasterGuard AI",
    description="Live hazard monitoring and forecast-based screening indicators.",
    version="0.1.0",
)


@app.middleware("http")
async def disable_api_caching(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


LEGACY_FRONTEND_FILES = {
    "index.html": ("index.html", "index (2).html"),
    "styles.css": ("styles.css", "styles (1).css"),
}


def resolve_frontend_asset(path: str) -> Path:
    frontend_root = FRONTEND_DIR.resolve()
    candidates = [path]
    if path in LEGACY_FRONTEND_FILES:
        candidates = list(LEGACY_FRONTEND_FILES[path])
    for candidate in candidates:
        resolved = (frontend_root / candidate).resolve()
        if frontend_root not in resolved.parents:
            raise HTTPException(404, "Asset not found.")
        if resolved.exists():
            return resolved
    unresolved = (frontend_root / path).resolve()
    if frontend_root not in unresolved.parents:
        raise HTTPException(404, "Asset not found.")
    return unresolved


def _published_at(value: object) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        published = parsedate_to_datetime(value)
    except (TypeError, ValueError):
        try:
            published = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    if published.tzinfo is None:
        published = published.replace(tzinfo=timezone.utc)
    return published.astimezone(timezone.utc)


@app.get("/static/{asset_path:path}")
async def static_asset(asset_path: str, request: Request) -> Response:
    asset = resolve_frontend_asset(asset_path)
    if asset == (FRONTEND_DIR / "index.html").resolve():
        if not current_user(request):
            return RedirectResponse("/login")
        response = FileResponse(asset)
        response.headers["Cache-Control"] = "no-store, private"
        return response
    return FileResponse(asset)


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "DisasterGuard AI"}


@app.get("/api/monitor", dependencies=[Depends(require_user)])
async def monitor(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    radius_km: int = Query(250, ge=25, le=1000),
) -> dict:
    return await get_monitor(latitude, longitude, radius_km)


@app.get("/api/places", dependencies=[Depends(require_user)])
async def search_places(q: str = Query(..., min_length=3, max_length=120)) -> dict:
    query = " ".join(q.replace(",", " ").split()).casefold()
    if query in {"kochi", "cochin", "kochi kerala", "kochi india", "kochi kerala india", "കൊച്ചി"}:
        return {"place": KOCHI}
    if query in {"maldives", "republic of maldives"}:
        return {"place": MALDIVES}
    if len(query) < 3:
        return {"place": None}

    providers = (
        ("https://photon.komoot.io/api/", {"q": q.strip(), "limit": 1, "lang": "en"}),
        ("https://geocoding-api.open-meteo.com/v1/search", {"name": q.strip(), "count": 1, "language": "en"}),
    )
    received_empty_result = False
    async with httpx.AsyncClient(timeout=4.0) as client:
        for url, params in providers:
            try:
                response = await client.get(url, params=params)
                response.raise_for_status()
                data = response.json()
                if "q" in params:
                    matches = data["features"]
                    if matches:
                        feature = matches[0]
                        longitude, latitude = feature["geometry"]["coordinates"]
                        properties = feature["properties"]
                        region = properties.get("state")
                else:
                    matches = data.get("results", [])
                    if matches:
                        properties = matches[0]
                        latitude, longitude = properties["latitude"], properties["longitude"]
                        region = properties.get("admin1")
                if not matches:
                    received_empty_result = True
                    continue
                if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
                    raise ValueError("Invalid coordinates")
                parts = dict.fromkeys(filter(None, (properties.get("name") or q, region, properties.get("country"))))
                return {"place": {"name": ", ".join(parts), "latitude": latitude, "longitude": longitude}}
            except (httpx.HTTPError, KeyError, IndexError, AttributeError, TypeError, ValueError) as exc:
                LOGGER.warning("Place lookup failed for %s (%s)", url, type(exc).__name__)

    if received_empty_result:
        return {"place": None}
    raise HTTPException(502, "Place search is temporarily unavailable.")


async def _recent_events() -> dict:
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            alerts = await fetch_gdacs(client, 0, 0)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="GDACS event feed is unavailable.") from exc
    now = datetime.now(timezone.utc)
    cutoff = now - LIVE_EVENT_AGE
    recent = [
        (published, alert)
        for alert in alerts
        if (published := _published_at(alert.get("published"))) is not None
        and cutoff <= published <= now
    ]
    recent.sort(key=lambda item: item[0], reverse=True)
    return {"alerts": [alert for _, alert in recent]}


@app.get("/api/public/events", include_in_schema=False)
async def public_events() -> dict:
    return await _recent_events()


@app.get("/api/events", dependencies=[Depends(require_user)])
async def events() -> dict:
    return await _recent_events()


app.include_router(auth_router)
app.include_router(chatbot_router)
app.include_router(intelligence_router)
app.include_router(response_router)


@app.get("/login", include_in_schema=False)
async def login_page(request: Request):
    if current_user(request):
        return RedirectResponse("/")
    response = FileResponse(FRONTEND_DIR / "login.html")
    response.headers["Cache-Control"] = "no-store, private"
    return response


@app.get("/", include_in_schema=False)
async def dashboard(request: Request):
    if not current_user(request):
        return RedirectResponse("/login")
    response = FileResponse(FRONTEND_DIR / "index.html")
    response.headers["Cache-Control"] = "no-store, private"
    return response

# ---------- Flood risk (ML, rainfall-based) ----------
from backend.services.flood_live import predict_flood


@app.get("/api/predict/flood", dependencies=[Depends(require_user)])
def flood_prediction(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
) -> dict:
    # def (async alla): predict_flood blocking aanu, FastAPI threadpool-il run cheyyum
    try:
        return predict_flood(latitude, longitude)
    except Exception as exc:
        LOGGER.warning("Flood screening unavailable (%s)", type(exc).__name__)
        raise HTTPException(status_code=502, detail="Flood screening is unavailable.") from exc
