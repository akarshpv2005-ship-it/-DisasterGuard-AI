"""Authenticated community reports, watchlists, and voluntary family check-ins."""

import hashlib
import io
import os
import re
import secrets
import sqlite3
import time
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from backend import auth
from backend.services.hazards import distance_km

router = APIRouter(prefix="/api/response")
Hazard = Literal["cyclone", "earthquake", "flood", "wildfire", "landslide", "tsunami"]
ReportStatus = Literal["Pending verification", "Under review", "Verified", "Rejected", "Resolved"]
SafetyStatus = Literal["Safe", "Need Assistance", "Unknown"]
SCHEMA = """
CREATE TABLE IF NOT EXISTS dg_reports (
    id INTEGER PRIMARY KEY, owner TEXT NOT NULL, category TEXT NOT NULL, title TEXT NOT NULL,
    description TEXT NOT NULL, latitude REAL NOT NULL, longitude REAL NOT NULL,
    occurred TEXT NOT NULL, status TEXT NOT NULL, created REAL NOT NULL, fingerprint TEXT UNIQUE
);
CREATE INDEX IF NOT EXISTS dg_reports_owner_created ON dg_reports(owner, created);
CREATE TABLE IF NOT EXISTS dg_report_photos (
    report_id INTEGER PRIMARY KEY, data BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS dg_watchlist (
    id INTEGER PRIMARY KEY, owner TEXT NOT NULL, name TEXT NOT NULL, latitude REAL NOT NULL,
    longitude REAL NOT NULL, minimum_severity TEXT NOT NULL, UNIQUE(owner, latitude, longitude)
);
CREATE TABLE IF NOT EXISTS dg_family_invites (
    digest TEXT PRIMARY KEY, owner TEXT NOT NULL, expires REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS dg_family_links (
    first TEXT NOT NULL, second TEXT NOT NULL, PRIMARY KEY(first, second)
);
CREATE TABLE IF NOT EXISTS dg_checkins (
    owner TEXT PRIMARY KEY, status TEXT NOT NULL, latitude REAL, longitude REAL, updated REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS dg_notifications (
    id INTEGER PRIMARY KEY, owner TEXT NOT NULL, fingerprint TEXT NOT NULL,
    title TEXT NOT NULL, location TEXT NOT NULL, severity TEXT NOT NULL,
    url TEXT, created REAL NOT NULL, read INTEGER NOT NULL DEFAULT 0,
    UNIQUE(owner, fingerprint)
);
CREATE TABLE IF NOT EXISTS dg_sos_contacts (
    id INTEGER PRIMARY KEY, owner TEXT NOT NULL, name TEXT NOT NULL, phone TEXT NOT NULL,
    UNIQUE(owner, phone)
);
"""


def database():
    with auth._db(check_same_thread=False) as connection:
        connection.row_factory = sqlite3.Row
        connection.executescript(SCHEMA)
        yield connection


def mutation(request: Request):
    origin = request.headers.get("origin")
    if request.headers.get("sec-fetch-site") in {"cross-site", "same-site"} or (
        origin and origin != str(request.base_url).rstrip("/")
    ):
        raise HTTPException(403, "Cross-site updates are blocked.")


def is_admin(username):
    return username in {name.strip() for name in os.environ.get("DG_REPORT_ADMINS", "").split(",")}


class Coordinates(BaseModel):
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class Report(Coordinates):
    category: Hazard
    title: str = Field(min_length=3, max_length=120, pattern=r"\S")
    description: str = Field(min_length=10, max_length=2000, pattern=r"\S")
    occurred: datetime


@router.get("/reports")
def reports(user: str = Depends(auth.require_user), db=Depends(database)):
    admin = is_admin(user)
    columns = ("id, category, title, description, latitude, longitude, occurred, status, "
               "EXISTS(SELECT 1 FROM dg_report_photos WHERE report_id=dg_reports.id) AS has_photo")
    public = db.execute(
        f"SELECT {columns} FROM dg_reports WHERE status IN ('Verified','Resolved') ORDER BY id DESC LIMIT 200"
    ).fetchall()
    own = db.execute(
        f"SELECT {columns} FROM dg_reports WHERE owner=? ORDER BY id DESC LIMIT 100", (user,)
    ).fetchall()
    queue = db.execute(
        f"SELECT {columns} FROM dg_reports WHERE status IN ('Pending verification','Under review','Verified') ORDER BY id DESC LIMIT 100"
    ).fetchall() if admin else []
    return {"items": list(map(dict, public)), "own": list(map(dict, own)), "queue": list(map(dict, queue))}


@router.post("/reports", status_code=201, dependencies=[Depends(mutation)])
def create_report(body: Report, user: str = Depends(auth.require_user), db=Depends(database)):
    now = time.time()
    if body.occurred.utcoffset() is None or body.occurred.timestamp() > now + 300:
        raise HTTPException(422, "Use a timezone-aware incident date in the past.")
    key = (body.category, body.title.strip().casefold(), round(body.latitude, 3),
           round(body.longitude, 3), int(body.occurred.timestamp() / 3600))
    fingerprint = hashlib.sha256(repr(key).encode()).hexdigest()
    db.execute("BEGIN IMMEDIATE")
    count = db.execute(
        "SELECT COUNT(*) FROM dg_reports WHERE owner=? AND created>=?", (user, now - 3600)
    ).fetchone()[0]
    if count >= 5:
        raise HTTPException(429, "The hourly incident submission limit has been reached.")
    try:
        cursor = db.execute(
            """INSERT INTO dg_reports(owner,category,title,description,latitude,longitude,occurred,status,created,fingerprint)
               VALUES (?,?,?,?,?,?,?,'Pending verification',?,?)""",
            (user, body.category, body.title.strip(), body.description.strip(), body.latitude,
             body.longitude, body.occurred.isoformat(), now, fingerprint),
        )
    except sqlite3.IntegrityError as exc:
        raise HTTPException(409, "A similar report already exists for that location and time.") from exc
    db.commit()
    return {"id": cursor.lastrowid, "status": "Pending verification"}


class Review(BaseModel):
    status: ReportStatus


@router.patch("/reports/{report_id}", dependencies=[Depends(mutation)])
def review(report_id: int, body: Review, user: str = Depends(auth.require_user), db=Depends(database)):
    if not is_admin(user):
        raise HTTPException(403, "Report review requires administrator access.")
    if not db.execute("UPDATE dg_reports SET status=? WHERE id=?", (body.status, report_id)).rowcount:
        raise HTTPException(404, "Report unavailable.")
    db.commit()
    return {"status": body.status}


@router.put("/reports/{report_id}/photo", dependencies=[Depends(mutation)])
async def upload_photo(report_id: int, request: Request, user: str = Depends(auth.require_user), db=Depends(database)):
    report = db.execute("SELECT owner,status FROM dg_reports WHERE id=?", (report_id,)).fetchone()
    if not report or report["owner"] != user:
        raise HTTPException(404, "Report unavailable.")
    if report["status"] != "Pending verification":
        raise HTTPException(409, "Photos can be added while the report is pending verification.")
    if request.headers.get("content-type") not in {"image/png", "image/jpeg", "image/webp"}:
        raise HTTPException(415, "Choose a PNG, JPEG or WebP image.")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > 5_000_000:
            raise HTTPException(413, "Choose an image up to 5 MB.")
        data.extend(chunk)
    safe_image = await run_in_threadpool(prepare_photo, data)
    db.execute("BEGIN IMMEDIATE")
    status = db.execute("SELECT status FROM dg_reports WHERE id=?", (report_id,)).fetchone()
    if status["status"] != "Pending verification":
        raise HTTPException(409, "This report is already under review.")
    db.execute(
        "INSERT INTO dg_report_photos VALUES (?,?) ON CONFLICT(report_id) DO UPDATE SET data=excluded.data",
        (report_id, safe_image),
    )
    db.commit()
    return {"saved": True}


def prepare_photo(data):
    try:
        with Image.open(io.BytesIO(data), formats=("PNG", "JPEG", "WEBP")) as image:
            if image.width * image.height > 16_000_000 or getattr(image, "is_animated", False):
                raise HTTPException(422, "Choose a single image up to 16 megapixels.")
            converted = ImageOps.exif_transpose(image).convert("RGB")
            converted.thumbnail((1600, 1600))
            output = io.BytesIO()
            converted.save(output, "JPEG", quality=85)
            return output.getvalue()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, "The image could not be decoded safely.") from exc


@router.get("/reports/{report_id}/photo")
def report_photo(report_id: int, user: str = Depends(auth.require_user), db=Depends(database)):
    row = db.execute(
        """SELECT owner,status,data FROM dg_reports
           JOIN dg_report_photos ON report_id=dg_reports.id WHERE dg_reports.id=?""",
        (report_id,),
    ).fetchone()
    if not row or not (row["owner"] == user or is_admin(user) or row["status"] in ("Verified", "Resolved")):
        raise HTTPException(404, "Photo unavailable.")
    return Response(content=row["data"], media_type="image/jpeg", headers={"X-Content-Type-Options": "nosniff"})


class WatchLocation(Coordinates):
    name: str = Field(min_length=1, max_length=80, pattern=r"\S")
    minimum_severity: Literal["Moderate", "High", "Critical"] = "High"


@router.get("/watchlist")
def watchlist(user: str = Depends(auth.require_user), db=Depends(database)):
    return [dict(row) for row in db.execute(
        "SELECT id,name,latitude,longitude,minimum_severity FROM dg_watchlist WHERE owner=? ORDER BY id",
        (user,),
    )]


@router.post("/watchlist", dependencies=[Depends(mutation)])
def save_watch(body: WatchLocation, user: str = Depends(auth.require_user), db=Depends(database)):
    db.execute("BEGIN IMMEDIATE")
    if db.execute("SELECT COUNT(*) FROM dg_watchlist WHERE owner=?", (user,)).fetchone()[0] >= 30:
        if not db.execute(
            "SELECT 1 FROM dg_watchlist WHERE owner=? AND latitude=? AND longitude=?",
            (user, body.latitude, body.longitude),
        ).fetchone():
            raise HTTPException(409, "Save up to 30 locations.")
    db.execute(
        """INSERT INTO dg_watchlist(owner,name,latitude,longitude,minimum_severity) VALUES (?,?,?,?,?)
           ON CONFLICT(owner,latitude,longitude) DO UPDATE SET
           name=excluded.name, minimum_severity=excluded.minimum_severity""",
        (user, body.name.strip(), body.latitude, body.longitude, body.minimum_severity),
    )
    db.commit()
    return {"saved": True}


@router.delete("/watchlist/{location_id}", dependencies=[Depends(mutation)])
def remove_watch(location_id: int, user: str = Depends(auth.require_user), db=Depends(database)):
    db.execute("DELETE FROM dg_watchlist WHERE owner=? AND id=?", (user, location_id))
    db.commit()
    return {"removed": True}


@router.get("/notifications")
def notifications(user: str = Depends(auth.require_user), db=Depends(database)):
    return [dict(row) for row in db.execute(
        "SELECT id,title,location,severity,url,created,read FROM dg_notifications WHERE owner=? ORDER BY id DESC LIMIT 200",
        (user,),
    )]


@router.post("/notifications/refresh", dependencies=[Depends(mutation)])
def refresh_notifications(user: str = Depends(auth.require_user), db=Depends(database)):
    # Import here because the application registers this router.
    import anyio
    from backend.app import _recent_events

    watches = watchlist(user, db)
    if not watches:
        return {"added": 0}
    alerts = anyio.from_thread.run(_recent_events)["alerts"]
    ranks = {"Moderate": 1, "High": 2, "Critical": 3}
    gdacs_levels = {"orange": "Moderate", "red": "High"}
    added = 0
    for alert in alerts:
        severity = gdacs_levels.get(str(alert.get("alert_level")).strip().lower())
        lat, lon = alert.get("latitude"), alert.get("longitude")
        if severity is None or lat is None or lon is None:
            continue
        for watch in watches:
            if ranks[severity] < ranks[watch["minimum_severity"]]:
                continue
            if distance_km(lat, lon, watch["latitude"], watch["longitude"]) > 100:
                continue
            key = (watch["id"], alert.get("link") or alert["title"], severity)
            cursor = db.execute(
                """INSERT OR IGNORE INTO dg_notifications(owner,fingerprint,title,location,severity,url,created)
                   VALUES (?,?,?,?,?,?,?)""",
                (user, repr(key), alert["title"], watch["name"], severity, alert.get("link"), time.time()),
            )
            added += cursor.rowcount
    db.commit()
    return {"added": added}


@router.patch("/notifications/{notification_id}", dependencies=[Depends(mutation)])
def read_notification(notification_id: int, user: str = Depends(auth.require_user), db=Depends(database)):
    if not db.execute(
        "UPDATE dg_notifications SET read=1 WHERE owner=? AND id=?", (user, notification_id)
    ).rowcount:
        raise HTTPException(404, "Notification unavailable.")
    db.commit()
    return {"read": True}


class Contact(BaseModel):
    name: str = Field(min_length=1, max_length=80, pattern=r"\S")
    phone: str = Field(min_length=5, max_length=25, pattern=r"^\+?[0-9 ()-]+$")


@router.get("/sos/contacts")
def contacts(user: str = Depends(auth.require_user), db=Depends(database)):
    return [dict(row) for row in db.execute(
        "SELECT id,name,phone FROM dg_sos_contacts WHERE owner=? ORDER BY name", (user,)
    )]


@router.post("/sos/contacts", dependencies=[Depends(mutation)])
def save_contact(body: Contact, user: str = Depends(auth.require_user), db=Depends(database)):
    phone = re.sub(r"[^+0-9]", "", body.phone)
    if not 5 <= len(phone.lstrip("+")) <= 15:
        raise HTTPException(422, "Enter a phone number with 5 to 15 digits.")
    db.execute("BEGIN IMMEDIATE")
    existing = contacts(user, db)
    if len(existing) >= 20 and all(contact["phone"] != phone for contact in existing):
        raise HTTPException(409, "Save up to 20 trusted contacts.")
    db.execute(
        """INSERT INTO dg_sos_contacts(owner,name,phone) VALUES (?,?,?)
           ON CONFLICT(owner,phone) DO UPDATE SET name=excluded.name""",
        (user, body.name.strip(), phone),
    )
    db.commit()
    return {"saved": True}


@router.delete("/sos/contacts/{contact_id}", dependencies=[Depends(mutation)])
def remove_contact(contact_id: int, user: str = Depends(auth.require_user), db=Depends(database)):
    db.execute("DELETE FROM dg_sos_contacts WHERE owner=? AND id=?", (user, contact_id))
    db.commit()
    return {"removed": True}


class Invite(BaseModel):
    token: str = Field(min_length=20, max_length=120)


def invite_digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


@router.post("/family/invite", dependencies=[Depends(mutation)])
def invite(user: str = Depends(auth.require_user), db=Depends(database)):
    token = secrets.token_urlsafe(24)
    db.execute("BEGIN IMMEDIATE")
    db.execute("DELETE FROM dg_family_invites WHERE expires<?", (time.time(),))
    if db.execute("SELECT COUNT(*) FROM dg_family_invites WHERE owner=?", (user,)).fetchone()[0] >= 10:
        raise HTTPException(429, "Too many outstanding invites.")
    db.execute("INSERT INTO dg_family_invites VALUES (?,?,?)", (invite_digest(token), user, time.time() + 86400))
    db.commit()
    return {"token": token, "expires_in_hours": 24}


@router.post("/family/accept", dependencies=[Depends(mutation)])
def accept(body: Invite, user: str = Depends(auth.require_user), db=Depends(database)):
    digest = invite_digest(body.token)
    db.execute("BEGIN IMMEDIATE")
    entry = db.execute("SELECT owner FROM dg_family_invites WHERE digest=? AND expires>?", (digest, time.time())).fetchone()
    if not entry or entry["owner"] == user:
        raise HTTPException(404, "Invitation is invalid or expired.")
    db.execute("INSERT OR IGNORE INTO dg_family_links VALUES (?,?)", sorted((entry["owner"], user)))
    db.execute("DELETE FROM dg_family_invites WHERE digest=?", (digest,))
    db.commit()
    return {"accepted": True}


class CheckIn(BaseModel):
    status: SafetyStatus
    location: Coordinates | None = None


@router.post("/family/check-in", dependencies=[Depends(mutation)])
def check_in(body: CheckIn, user: str = Depends(auth.require_user), db=Depends(database)):
    point = body.location
    db.execute(
        """INSERT INTO dg_checkins VALUES (?,?,?,?,?) ON CONFLICT(owner) DO UPDATE SET
           status=excluded.status, latitude=excluded.latitude, longitude=excluded.longitude, updated=excluded.updated""",
        (user, body.status, point.latitude if point else None, point.longitude if point else None, time.time()),
    )
    db.commit()
    return {"shared": True}


@router.get("/family")
def family(user: str = Depends(auth.require_user), db=Depends(database)):
    return [dict(row) for row in db.execute(
        """WITH members(name) AS (
               SELECT second FROM dg_family_links WHERE first=?
               UNION SELECT first FROM dg_family_links WHERE second=?
           ) SELECT name, COALESCE(status,'Unknown') AS status,
                    CASE WHEN updated > ? THEN latitude END AS latitude,
                    CASE WHEN updated > ? THEN longitude END AS longitude, updated
             FROM members LEFT JOIN dg_checkins ON owner=name ORDER BY name""",
        (user, user, time.time() - 3600, time.time() - 3600),
    )]


@router.delete("/family/{member}", dependencies=[Depends(mutation)])
def remove_member(member: str, user: str = Depends(auth.require_user), db=Depends(database)):
    db.execute("DELETE FROM dg_family_links WHERE first=? AND second=?", sorted((user, member)))
    db.commit()
    return {"removed": True}
