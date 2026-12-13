"""Simple login system for DisasterGuard AI (SQLite + PBKDF2 + signed cookie). No extra packages needed."""
import base64
import binascii
import hashlib
import hmac
import os
import re
import secrets
import smtplib
import sqlite3
import time
from contextlib import contextmanager
from email.message import EmailMessage
from pathlib import Path
from typing import Generator

from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

DB_DIR = Path(__file__).resolve().parent / "database"
DB_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DB_DIR / "users.db"
SECRET_PATH = DB_DIR / ".session_secret"
load_dotenv(Path(__file__).resolve().parent / ".env")
load_dotenv(DB_DIR / ".env")
COOKIE = "dg_session"
SESSION_SECONDS = 60 * 60 * 12
REMEMBER_SECONDS = 60 * 60 * 24 * 30
PBKDF2_ROUNDS = 200_000
CODE_SECONDS = 5 * 60
CODE_ATTEMPTS = 5
CODE_RESEND_SECONDS = 60
MAX_RESET_REQUESTS_PER_HOUR = 5
RESET_SESSION_SECONDS = 10 * 60

router = APIRouter(prefix="/api/auth", tags=["auth"])
_failed: dict[str, list[float]] = {}


def _secret() -> bytes:
    env = os.environ.get("DG_SECRET")
    if env:
        return env.encode()
    if not SECRET_PATH.exists():
        SECRET_PATH.write_text(secrets.token_hex(32))
    return SECRET_PATH.read_text().strip().encode()


@contextmanager
def _db(*, check_same_thread: bool = True) -> Generator[sqlite3.Connection, None, None]:
    conn = sqlite3.connect(DB_PATH, check_same_thread=check_same_thread)
    try:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS users ("
            "username TEXT PRIMARY KEY, salt TEXT NOT NULL, pw_hash TEXT NOT NULL, "
            "created_at REAL NOT NULL, name TEXT NOT NULL DEFAULT '')"
        )
        columns = {row[1] for row in conn.execute("PRAGMA table_info(users)")}
        if "name" not in columns:
            conn.execute("ALTER TABLE users ADD COLUMN name TEXT NOT NULL DEFAULT ''")
        if "email" not in columns:
            conn.execute("ALTER TABLE users ADD COLUMN email TEXT")
        if "email_verified" not in columns:
            conn.execute("ALTER TABLE users ADD COLUMN email_verified INTEGER NOT NULL DEFAULT 0")
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_verified_email "
            "ON users(email) WHERE email IS NOT NULL AND email_verified=1"
        )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS auth_sessions ("
            "token_hash TEXT PRIMARY KEY, username TEXT NOT NULL, expires_at REAL NOT NULL)"
        )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS pending_registrations ("
            "username TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, name TEXT NOT NULL DEFAULT '', "
            "salt TEXT NOT NULL, "
            "pw_hash TEXT NOT NULL, code_hash TEXT NOT NULL, expires_at REAL NOT NULL, "
            "attempts INTEGER NOT NULL, created_at REAL NOT NULL)"
        )
        pending_columns = {
            row[1] for row in conn.execute("PRAGMA table_info(pending_registrations)")
        }
        if "name" not in pending_columns:
            conn.execute(
                "ALTER TABLE pending_registrations ADD COLUMN name TEXT NOT NULL DEFAULT ''"
            )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS password_resets ("
            "username TEXT PRIMARY KEY, code_hash TEXT NOT NULL, expires_at REAL NOT NULL, "
            "attempts INTEGER NOT NULL, last_sent_at REAL NOT NULL)"
        )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS password_reset_otps ("
            "email TEXT PRIMARY KEY, username TEXT NOT NULL, code_hash TEXT NOT NULL, "
            "expires_at REAL NOT NULL, attempts INTEGER NOT NULL)"
        )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS password_reset_sessions ("
            "token_hash TEXT PRIMARY KEY, username TEXT NOT NULL, expires_at REAL NOT NULL)"
        )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS password_reset_rate_limits ("
            "email_hash TEXT PRIMARY KEY, last_sent_at REAL NOT NULL, "
            "window_started_at REAL NOT NULL, request_count INTEGER NOT NULL)"
        )
        rate_limit_columns = {
            row[1] for row in conn.execute("PRAGMA table_info(password_reset_rate_limits)")
        }
        if "window_started_at" not in rate_limit_columns:
            conn.execute(
                "ALTER TABLE password_reset_rate_limits "
                "ADD COLUMN window_started_at REAL NOT NULL DEFAULT 0"
            )
        if "request_count" not in rate_limit_columns:
            conn.execute(
                "ALTER TABLE password_reset_rate_limits "
                "ADD COLUMN request_count INTEGER NOT NULL DEFAULT 0"
            )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS pending_recovery_emails ("
            "username TEXT PRIMARY KEY, email TEXT NOT NULL UNIQUE, code_hash TEXT NOT NULL, "
            "expires_at REAL NOT NULL, attempts INTEGER NOT NULL, created_at REAL NOT NULL)"
        )
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _hash(password: str, salt: bytes) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, PBKDF2_ROUNDS).hex()


def _sign(payload: str) -> str:
    return hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()


def _make_token(username: str, expires_at: int, session_id: str) -> str:
    payload = base64.urlsafe_b64encode(
        f"{username}|{expires_at}|{session_id}".encode()
    ).decode()
    return f"{payload}.{_sign(payload)}"


def _token_claims(request: Request) -> tuple[str, int, str] | None:
    token = request.cookies.get(COOKIE)
    if not token or "." not in token:
        return None
    payload, sig = token.rsplit(".", 1)
    if not hmac.compare_digest(sig, _sign(payload)):
        return None
    try:
        username, expires, session_id = base64.urlsafe_b64decode(payload.encode()).decode().rsplit("|", 2)
        expires_at = int(expires)
    except (binascii.Error, UnicodeDecodeError, ValueError):
        return None
    if not username or not session_id or expires_at <= time.time():
        return None
    return username, expires_at, session_id


def current_user(request: Request) -> str | None:
    claims = _token_claims(request)
    if not claims:
        return None
    username, expires_at, session_id = claims
    with _db() as conn:
        row = conn.execute(
            "SELECT 1 FROM auth_sessions WHERE token_hash=? AND username=? AND expires_at=?",
            (hashlib.sha256(session_id.encode()).hexdigest(), username, expires_at),
        ).fetchone()
    return username if row else None


def require_user(request: Request) -> str:
    username = current_user(request)
    if not username:
        raise HTTPException(401, "Not signed in.")
    return username


def _secure_cookie() -> bool:
    configured_secure = os.environ.get("DG_COOKIE_SECURE")
    if configured_secure is not None:
        return configured_secure.strip().lower() in {"1", "true", "yes"}
    return (
        os.environ.get("DG_ENV", "").lower() in {"production", "prod"}
        or os.environ.get("ENVIRONMENT", "").lower() in {"production", "prod"}
    )


def _set_cookie(response: Response, username: str, remember_me: bool = False) -> None:
    duration = REMEMBER_SECONDS if remember_me else SESSION_SECONDS
    expires_at = int(time.time()) + duration
    session_id = secrets.token_urlsafe(32)
    with _db() as conn:
        conn.execute(
            "INSERT INTO auth_sessions (token_hash,username,expires_at) VALUES (?,?,?)",
            (hashlib.sha256(session_id.encode()).hexdigest(), username, expires_at),
        )
    response.set_cookie(
        COOKIE,
        _make_token(username, expires_at, session_id),
        max_age=duration if remember_me else None,
        httponly=True,
        secure=_secure_cookie(),
        samesite="lax",
        path="/",
    )


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=8, max_length=128)
    remember_me: bool = False


class Registration(Credentials):
    username: str = Field(min_length=3, max_length=32)
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=254)


class EmailVerification(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    code: str = Field(min_length=6, max_length=6)


class PasswordResetRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class RecoveryEmailRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class RecoveryEmailVerification(BaseModel):
    code: str = Field(min_length=6, max_length=6)


class OTPVerification(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    otp: str = Field(min_length=6, max_length=6)


class PasswordReset(BaseModel):
    reset_token: str = Field(min_length=32, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)


def _validate_email(email: str) -> str:
    normalized = email.strip().lower()
    if not re.fullmatch(r"[^@\s]{1,64}@[^@\s.]+(?:\.[^@\s.]+)+", normalized):
        raise HTTPException(400, "Enter a valid email address.")
    return normalized


def _smtp_settings() -> tuple[str, int, str, str, str]:
    host = os.environ.get("SMTP_HOST") or os.environ.get("DG_SMTP_HOST")
    username = os.environ.get("SMTP_EMAIL") or os.environ.get("DG_SMTP_USERNAME")
    password = os.environ.get("SMTP_PASSWORD") or os.environ.get("DG_SMTP_PASSWORD")
    sender = os.environ.get("SMTP_EMAIL") or os.environ.get("DG_SMTP_FROM") or username
    try:
        port = int(os.environ.get("SMTP_PORT") or os.environ.get("DG_SMTP_PORT", "587"))
    except ValueError as exc:
        raise HTTPException(503, "Email delivery is not configured correctly.") from exc
    if not all((host, username, password, sender)) or not 1 <= port <= 65535:
        raise HTTPException(503, "Email delivery is not configured. Contact your system administrator.")
    return host, port, username, password, sender


def _send_code_email(address: str, purpose: str, code: str) -> None:
    host, port, username, password, sender = _smtp_settings()
    message = EmailMessage()
    if purpose == "Password reset":
        message["Subject"] = "DisasterGuard AI - Password Reset Verification Code"
        message.set_content(
            "Hello,\n\n"
            "We received a request to reset your DisasterGuard AI account password.\n\n"
            f"Your verification code is: {code}\n\n"
            f"This code expires in {CODE_SECONDS // 60} minutes.\n\n"
            "If you did not request this password reset, please ignore this email.\n\n"
            "Regards,\n"
            "DisasterGuard AI Security Team."
        )
    else:
        message["Subject"] = f"DisasterGuard AI {purpose} code"
        message.set_content(
            f"Your DisasterGuard AI {purpose.lower()} code is {code}. "
            f"It expires in {CODE_SECONDS // 60} minutes. If you did not request this, ignore this email."
        )
    message["From"] = sender
    message["To"] = address
    try:
        with smtplib.SMTP(host, port, timeout=15) as server:
            server.starttls()
            server.login(username, password)
            server.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        raise HTTPException(503, "Could not send email. Check the email server configuration.") from exc


def _new_code() -> str:
    return f"{secrets.randbelow(1_000_000):06d}"


def _code_hash(purpose: str, username: str, code: str) -> str:
    message = f"{purpose}|{username}|{code}".encode()
    return hmac.new(_secret(), message, hashlib.sha256).hexdigest()


def _email_hash(email: str) -> str:
    return hmac.new(_secret(), f"password-reset-rate|{email}".encode(), hashlib.sha256).hexdigest()


def _validate_reset_password(password: str) -> None:
    if (
        not re.search(r"[A-Z]", password)
        or not re.search(r"[a-z]", password)
        or not re.search(r"\d", password)
        or not re.search(r"[^A-Za-z0-9]", password)
    ):
        raise HTTPException(
            400,
            "Password must include uppercase and lowercase letters, a number, and a special character.",
        )


@router.post("/register")
def register(body: Registration) -> dict:
    username = body.username.strip().lower()
    name = body.name.strip()
    if not name:
        raise HTTPException(400, "Enter your name.")
    if not re.fullmatch(r"[a-z0-9_.-]{3,32}", username):
        raise HTTPException(400, "Username: 3-32 letters, numbers, . _ - only.")
    email = _validate_email(body.email)
    now = time.time()
    with _db() as conn:
        if conn.execute("SELECT 1 FROM users WHERE lower(username)=?", (username,)).fetchone():
            raise HTTPException(409, "That username is already taken.")
        if conn.execute(
            "SELECT 1 FROM users WHERE lower(email)=?", (email,)
        ).fetchone():
            raise HTTPException(409, "That email is already in use.")
        pending = conn.execute(
            "SELECT email, created_at FROM pending_registrations WHERE username=?", (username,)
        ).fetchone()
        if pending and now - pending[1] < CODE_RESEND_SECONDS:
            raise HTTPException(429, "Please wait before requesting another verification code.")
        if conn.execute(
            "SELECT 1 FROM pending_registrations WHERE email=? AND username!=?", (email, username)
        ).fetchone():
            raise HTTPException(409, "That email is already being used for registration.")

    code = _new_code()
    _send_code_email(email, "Email verification", code)
    salt = secrets.token_bytes(16)
    with _db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO pending_registrations "
            "(username,email,name,salt,pw_hash,code_hash,expires_at,attempts,created_at) "
            "VALUES (?,?,?,?,?,?,?,0,?)",
            (
                username, email, name, salt.hex(), _hash(body.password, salt),
                _code_hash("registration", username, code), now + CODE_SECONDS, now,
            ),
        )
    return {"ok": True, "verification_required": True}


@router.post("/verify-registration")
def verify_registration(body: EmailVerification) -> dict:
    username = body.username.strip().lower()
    now = time.time()
    failure = None
    with _db() as conn:
        row = conn.execute(
            "SELECT email,salt,pw_hash,code_hash,expires_at,attempts,name "
            "FROM pending_registrations WHERE username=?",
            (username,),
        ).fetchone()
        if not row:
            failure = "Invalid or expired verification code."
        elif row[4] <= now:
            conn.execute("DELETE FROM pending_registrations WHERE username=?", (username,))
            failure = "Invalid or expired verification code."
        elif not hmac.compare_digest(_code_hash("registration", username, body.code), row[3]):
            attempts = row[5] + 1
            if attempts >= CODE_ATTEMPTS:
                conn.execute("DELETE FROM pending_registrations WHERE username=?", (username,))
            else:
                conn.execute(
                    "UPDATE pending_registrations SET attempts=? WHERE username=?",
                    (attempts, username),
                )
            failure = "Invalid or expired verification code."
        else:
            try:
                conn.execute(
                    "INSERT INTO users "
                    "(username,salt,pw_hash,created_at,email,email_verified,name) "
                    "VALUES (?,?,?,?,?,1,?)",
                    (username, row[1], row[2], now, row[0], row[6]),
                )
            except sqlite3.IntegrityError as exc:
                raise HTTPException(409, "Username or email is already in use.") from exc
            conn.execute("DELETE FROM pending_registrations WHERE username=?", (username,))
    if failure:
        raise HTTPException(400, failure)
    return {"ok": True, "username": username, "message": "Account created. Please sign in."}


def _issue_password_reset_otp(email: str) -> None:
    _smtp_settings()
    email = _validate_email(email)
    now = time.time()
    email_hash = _email_hash(email)
    with _db() as conn:
        previous = conn.execute(
            "SELECT last_sent_at,window_started_at,request_count "
            "FROM password_reset_rate_limits WHERE email_hash=?",
            (email_hash,),
        ).fetchone()
        if previous:
            if now - previous[0] < CODE_RESEND_SECONDS:
                return
            window_started_at = previous[1]
            request_count = previous[2]
            if now - window_started_at >= 60 * 60:
                window_started_at = now
                request_count = 0
            if request_count >= MAX_RESET_REQUESTS_PER_HOUR:
                return
            request_count += 1
        else:
            window_started_at = now
            request_count = 1
        conn.execute(
            "INSERT OR REPLACE INTO password_reset_rate_limits "
            "(email_hash,last_sent_at,window_started_at,request_count) VALUES (?,?,?,?)",
            (email_hash, now, window_started_at, request_count),
        )
        user = conn.execute(
            "SELECT username FROM users WHERE email=? AND email_verified=1", (email,)
        ).fetchone()
    if not user:
        return

    username = user[0]
    code = _new_code()
    _send_code_email(email, "Password reset", code)
    with _db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO password_reset_otps "
            "(email,username,code_hash,expires_at,attempts) VALUES (?,?,?,?,0)",
            (email, username, _code_hash("password-reset", email, code), now + CODE_SECONDS),
        )
        conn.execute("DELETE FROM password_reset_sessions WHERE username=?", (username,))


@router.post("/forgot-password")
def forgot_password(body: PasswordResetRequest) -> dict:
    _issue_password_reset_otp(body.email)
    return {"ok": True, "message": "If an account exists with this email, a verification code will be sent."}


@router.post("/resend-otp")
def resend_otp(body: PasswordResetRequest) -> dict:
    _issue_password_reset_otp(body.email)
    return {"ok": True, "message": "If an account exists with this email, a verification code will be sent."}


@router.post("/recovery-email/request")
def request_recovery_email(body: RecoveryEmailRequest, request: Request) -> dict:
    username = current_user(request)
    if not username:
        raise HTTPException(401, "Not signed in.")
    email = _validate_email(body.email)
    _smtp_settings()
    now = time.time()
    with _db() as conn:
        if conn.execute(
            "SELECT 1 FROM users WHERE email=? AND email_verified=1 AND username!=?",
            (email, username),
        ).fetchone():
            raise HTTPException(409, "That email is already in use.")
        pending = conn.execute(
            "SELECT email,created_at FROM pending_recovery_emails WHERE username=?",
            (username,),
        ).fetchone()
        if pending and now - pending[1] < CODE_RESEND_SECONDS:
            raise HTTPException(429, "Please wait before requesting another verification code.")
        if conn.execute(
            "SELECT 1 FROM pending_recovery_emails WHERE email=? AND username!=?",
            (email, username),
        ).fetchone():
            raise HTTPException(409, "That email is already being verified.")

    code = _new_code()
    _send_code_email(email, "Recovery email verification", code)
    with _db() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO pending_recovery_emails "
            "(username,email,code_hash,expires_at,attempts,created_at) VALUES (?,?,?, ?,0,?)",
            (username, email, _code_hash("recovery-email", username, code), now + CODE_SECONDS, now),
        )
    return {"ok": True, "message": "A verification code has been sent to that email address."}


@router.post("/recovery-email/verify")
def verify_recovery_email(body: RecoveryEmailVerification, request: Request) -> dict:
    username = current_user(request)
    if not username:
        raise HTTPException(401, "Not signed in.")
    now = time.time()
    failure = None
    with _db() as conn:
        row = conn.execute(
            "SELECT email,code_hash,expires_at,attempts FROM pending_recovery_emails WHERE username=?",
            (username,),
        ).fetchone()
        if not row:
            failure = "Invalid or expired verification code."
        elif row[2] <= now:
            conn.execute("DELETE FROM pending_recovery_emails WHERE username=?", (username,))
            failure = "Invalid or expired verification code."
        elif not hmac.compare_digest(_code_hash("recovery-email", username, body.code), row[1]):
            attempts = row[3] + 1
            if attempts >= CODE_ATTEMPTS:
                conn.execute("DELETE FROM pending_recovery_emails WHERE username=?", (username,))
            else:
                conn.execute(
                    "UPDATE pending_recovery_emails SET attempts=? WHERE username=?",
                    (attempts, username),
                )
            failure = "Invalid or expired verification code."
        else:
            try:
                conn.execute(
                    "UPDATE users SET email=?,email_verified=1 WHERE username=?",
                    (row[0], username),
                )
            except sqlite3.IntegrityError as exc:
                raise HTTPException(409, "That email is already in use.") from exc
            conn.execute("DELETE FROM pending_recovery_emails WHERE username=?", (username,))
            conn.execute("DELETE FROM password_reset_otps WHERE username=?", (username,))
            conn.execute("DELETE FROM password_reset_sessions WHERE username=?", (username,))
    if failure:
        raise HTTPException(400, failure)
    return {"ok": True}


@router.post("/verify-otp")
def verify_otp(body: OTPVerification) -> dict:
    email = _validate_email(body.email)
    now = time.time()
    failure = None
    reset_token = None
    with _db() as conn:
        row = conn.execute(
            "SELECT o.username,o.code_hash,o.expires_at,o.attempts "
            "FROM password_reset_otps o "
            "JOIN users u ON u.username=o.username AND u.email=o.email AND u.email_verified=1 "
            "WHERE o.email=?",
            (email,),
        ).fetchone()
        if not row:
            failure = "Invalid or expired verification code."
        elif row[2] <= now or row[3] >= CODE_ATTEMPTS:
            conn.execute("DELETE FROM password_reset_otps WHERE email=?", (email,))
            failure = "Invalid or expired verification code."
        elif not hmac.compare_digest(_code_hash("password-reset", email, body.otp), row[1]):
            attempts = row[3] + 1
            if attempts >= CODE_ATTEMPTS:
                conn.execute("DELETE FROM password_reset_otps WHERE email=?", (email,))
            else:
                conn.execute(
                    "UPDATE password_reset_otps SET attempts=? WHERE email=?",
                    (attempts, email),
                )
            failure = "Invalid or expired verification code."
        else:
            username = row[0]
            reset_token = secrets.token_urlsafe(32)
            conn.execute("DELETE FROM password_reset_sessions WHERE username=?", (username,))
            conn.execute(
                "INSERT INTO password_reset_sessions (token_hash,username,expires_at) VALUES (?,?,?)",
                (hashlib.sha256(reset_token.encode()).hexdigest(), username, now + RESET_SESSION_SECONDS),
            )
            conn.execute("DELETE FROM password_reset_otps WHERE email=?", (email,))
    if failure:
        raise HTTPException(400, failure)
    if reset_token is None:
        raise HTTPException(400, "Invalid or expired verification code.")
    return {"ok": True, "reset_token": reset_token}


@router.post("/reset-password")
def reset_password(body: PasswordReset) -> dict:
    if body.new_password != body.confirm_password:
        raise HTTPException(400, "Passwords do not match.")
    _validate_reset_password(body.new_password)
    token_hash = hashlib.sha256(body.reset_token.encode()).hexdigest()
    salt = secrets.token_bytes(16)
    now = time.time()
    failure = None
    with _db() as conn:
        row = conn.execute(
            "SELECT username,expires_at FROM password_reset_sessions WHERE token_hash=?",
            (token_hash,),
        ).fetchone()
        if not row:
            failure = "Invalid or expired password reset session."
        elif row[1] <= now:
            conn.execute("DELETE FROM password_reset_sessions WHERE token_hash=?", (token_hash,))
            failure = "Invalid or expired password reset session."
        else:
            username = row[0]
            updated = conn.execute(
                "UPDATE users SET salt=?,pw_hash=? WHERE username=? AND email_verified=1",
                (salt.hex(), _hash(body.new_password, salt), username),
            )
            if updated.rowcount != 1:
                failure = "Invalid or expired password reset session."
            conn.execute("DELETE FROM password_reset_sessions WHERE username=?", (username,))
            conn.execute("DELETE FROM password_reset_otps WHERE username=?", (username,))
            conn.execute("DELETE FROM auth_sessions WHERE username=?", (username,))
    if failure:
        raise HTTPException(400, failure)
    _failed.pop(username, None)
    return {"ok": True}


@router.post("/login")
def login(body: Credentials, response: Response) -> dict:
    identifier = body.username.strip().lower()
    now = time.time()
    attempts = [t for t in _failed.get(identifier, []) if now - t < 300]
    if len(attempts) >= 5:
        raise HTTPException(429, "Too many failed attempts. Try again in 5 minutes.")
    with _db() as conn:
        row = conn.execute(
            "SELECT salt,pw_hash,email_verified,username,name FROM users "
            "WHERE username=? OR (lower(email)=? AND email_verified=1) LIMIT 1",
            (identifier, identifier),
        ).fetchone()
    ok = bool(row) and hmac.compare_digest(_hash(body.password, bytes.fromhex(row[0])), row[1])
    if not ok:
        attempts.append(now)
        _failed[identifier] = attempts
        raise HTTPException(401, "Wrong email/username or password.")
    _failed.pop(identifier, None)
    _set_cookie(response, row[3], body.remember_me)
    return {
        "ok": True,
        "username": row[3],
        "name": row[4],
        "email_verified": bool(row[2]),
    }


@router.post("/logout")
def logout(request: Request, response: Response) -> dict:
    claims = _token_claims(request)
    if claims:
        _, _, session_id = claims
        with _db() as conn:
            conn.execute(
                "DELETE FROM auth_sessions WHERE token_hash=?",
                (hashlib.sha256(session_id.encode()).hexdigest(),),
            )
    response.delete_cookie(
        COOKIE,
        path="/",
        httponly=True,
        secure=_secure_cookie(),
        samesite="lax",
    )
    return {"ok": True}


@router.get("/me")
def me(request: Request) -> dict:
    user = require_user(request)
    if not user:
        raise HTTPException(401, "Not signed in.")
    return {"username": user}
