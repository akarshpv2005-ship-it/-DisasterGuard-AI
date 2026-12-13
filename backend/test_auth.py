import os
import secrets
import sqlite3
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from backend import auth
from backend.app import app


class AuthTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.sent_codes = []
        db_file = tempfile.NamedTemporaryFile(delete=False)
        self.db_path = Path(db_file.name)
        db_file.close()
        self.db_path_patch = patch.object(auth, "DB_PATH", self.db_path)
        self.settings_patch = patch.dict(os.environ, {
            "DG_SECRET": "test-session-secret",
            "SMTP_HOST": "smtp.example.test",
            "SMTP_PORT": "587",
            "SMTP_EMAIL": "noreply@example.test",
            "SMTP_PASSWORD": "test-password",
        })
        self.email_patch = patch.object(auth, "_send_code_email", side_effect=self._capture_code)
        self.db_path_patch.start()
        self.settings_patch.start()
        self.email_patch.start()
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
        )

    async def asyncTearDown(self):
        await self.client.aclose()
        self.email_patch.stop()
        self.settings_patch.stop()
        self.db_path_patch.stop()
        self.db_path.unlink(missing_ok=True)

    def _capture_code(self, address, purpose, code):
        self.sent_codes.append((address, purpose, code))

    async def _register_user(
        self, username="recover_user", email="recover@example.test", name="Recover User"
    ):
        response = await self.client.post(
            "/api/auth/register",
            json={
                "name": name,
                "username": username,
                "email": email,
                "password": "old-password",
            },
        )
        self.assertEqual(response.status_code, 200)
        code = self.sent_codes[-1][2]
        verified = await self.client.post(
            "/api/auth/verify-registration",
            json={"username": username, "code": code},
        )
        self.assertEqual(verified.status_code, 200)

    async def test_registration_requires_login_after_email_verification(self):
        response = await self.client.post(
            "/api/auth/register",
            json={
                "name": "New User",
                "username": "new_user",
                "email": "new@example.test",
                "password": "NewUserPass1!",
            },
        )
        self.assertEqual(response.status_code, 200)
        verified = await self.client.post(
            "/api/auth/verify-registration",
            json={"username": "new_user", "code": self.sent_codes[-1][2]},
        )
        self.assertEqual(verified.status_code, 200)
        self.assertNotIn("dg_session", verified.headers.get("set-cookie", ""))
        self.assertEqual((await self.client.get("/api/auth/me")).status_code, 401)
        duplicate_username = await self.client.post(
            "/api/auth/register",
            json={
                "name": "Another User",
                "username": "new_user",
                "email": "another@example.test",
                "password": "AnotherPass1!",
            },
        )
        duplicate_email = await self.client.post(
            "/api/auth/register",
            json={
                "name": "Another User",
                "username": "another_user",
                "email": "new@example.test",
                "password": "AnotherPass1!",
            },
        )
        self.assertEqual(duplicate_username.status_code, 409)
        self.assertEqual(duplicate_email.status_code, 409)

        wrong_password = await self.client.post(
            "/api/auth/login",
            json={"username": "new_user", "password": "WrongPassword1!"},
        )
        self.assertEqual(wrong_password.status_code, 401)

        login = await self.client.post(
            "/api/auth/login",
            json={
                "username": "new@example.test",
                "password": "NewUserPass1!",
                "remember_me": True,
            },
        )
        self.assertEqual(login.status_code, 200)
        self.assertIn("HttpOnly", login.headers["set-cookie"])
        self.assertIn(f"Max-Age={auth.REMEMBER_SECONDS}", login.headers["set-cookie"])
        self.assertEqual((await self.client.get("/api/auth/me")).json()["username"], "new_user")
        self.assertEqual((await self.client.get("/", follow_redirects=False)).status_code, 200)
        self.assertEqual((await self.client.get("/login", follow_redirects=False)).headers["location"], "/")
        self.assertEqual(
            (await self.client.get("/static/index.html", follow_redirects=False)).status_code,
            200,
        )

        logout = await self.client.post("/api/auth/logout")
        self.assertEqual(logout.status_code, 200)
        self.assertEqual((await self.client.get("/api/auth/me")).status_code, 401)
        dashboard = await self.client.get("/", follow_redirects=False)
        self.assertEqual(dashboard.headers["location"], "/login")
        self.assertEqual(
            (await self.client.get("/api/monitor?latitude=0&longitude=0")).status_code,
            401,
        )

        username_login = await self.client.post(
            "/api/auth/login",
            json={"username": "new_user", "password": "NewUserPass1!"},
        )
        self.assertEqual(username_login.status_code, 200)
        self.assertNotIn("Max-Age=", username_login.headers["set-cookie"])
        self.assertEqual((await self.client.get("/", follow_redirects=False)).status_code, 200)

    async def _request_otp(self, email="recover@example.test"):
        response = await self.client.post("/api/auth/forgot-password", json={"email": email})
        self.assertEqual(response.status_code, 200)
        return self.sent_codes[-1][2]

    async def test_complete_reset_flow_and_one_time_token(self):
        await self._register_user()
        bypass = await self.client.post(
            "/api/auth/reset-password",
            json={
                "reset_token": secrets.token_urlsafe(32),
                "new_password": "NewPass1!",
                "confirm_password": "NewPass1!",
            },
        )
        self.assertEqual(bypass.status_code, 400)
        otp = await self._request_otp()
        with auth._db() as conn:
            row = conn.execute(
                "SELECT code_hash,expires_at FROM password_reset_otps WHERE email=?",
                ("recover@example.test",),
            ).fetchone()
        self.assertNotEqual(row[0], otp)
        self.assertEqual(len(row[0]), 64)
        self.assertGreater(row[1] - time.time(), auth.CODE_SECONDS - 2)

        verified = await self.client.post(
            "/api/auth/verify-otp",
            json={"email": "recover@example.test", "otp": otp},
        )
        self.assertEqual(verified.status_code, 200)
        reset_token = verified.json()["reset_token"]
        replayed_otp = await self.client.post(
            "/api/auth/verify-otp",
            json={"email": "recover@example.test", "otp": otp},
        )
        self.assertEqual(replayed_otp.status_code, 400)

        reset = await self.client.post(
            "/api/auth/reset-password",
            json={
                "reset_token": reset_token,
                "new_password": "NewPass1!",
                "confirm_password": "NewPass1!",
            },
        )
        self.assertEqual(reset.status_code, 200)
        replayed_token = await self.client.post(
            "/api/auth/reset-password",
            json={
                "reset_token": reset_token,
                "new_password": "OtherPass2!",
                "confirm_password": "OtherPass2!",
            },
        )
        self.assertEqual(replayed_token.status_code, 400)

        old_login = await self.client.post(
            "/api/auth/login",
            json={"username": "recover_user", "password": "old-password"},
        )
        new_login = await self.client.post(
            "/api/auth/login",
            json={"username": "recover_user", "password": "NewPass1!"},
        )
        self.assertEqual(old_login.status_code, 401)
        self.assertEqual(new_login.status_code, 200)

    async def test_unknown_email_gets_same_generic_response_without_sending(self):
        await self._register_user()
        registered = await self.client.post(
            "/api/auth/forgot-password",
            json={"email": "recover@example.test"},
        )
        sent_count = len(self.sent_codes)
        unknown = await self.client.post(
            "/api/auth/forgot-password",
            json={"email": "unknown@example.test"},
        )
        self.assertEqual(registered.status_code, 200)
        self.assertEqual(unknown.status_code, 200)
        self.assertEqual(registered.json(), unknown.json())
        self.assertEqual(len(self.sent_codes), sent_count)

    async def test_otp_attempt_limit_expires_the_code(self):
        await self._register_user()
        otp = await self._request_otp()
        for _ in range(auth.CODE_ATTEMPTS):
            rejected = await self.client.post(
                "/api/auth/verify-otp",
                json={
                    "email": "recover@example.test",
                    "otp": "000000" if otp != "000000" else "000001",
                },
            )
            self.assertEqual(rejected.status_code, 400)
        correct_after_limit = await self.client.post(
            "/api/auth/verify-otp",
            json={"email": "recover@example.test", "otp": otp},
        )
        self.assertEqual(correct_after_limit.status_code, 400)

    async def test_expired_otp_is_rejected(self):
        await self._register_user()
        otp = await self._request_otp()
        with auth._db() as conn:
            conn.execute(
                "UPDATE password_reset_otps SET expires_at=? WHERE email=?",
                (time.time() - 1, "recover@example.test"),
            )
        response = await self.client.post(
            "/api/auth/verify-otp",
            json={"email": "recover@example.test", "otp": otp},
        )
        self.assertEqual(response.status_code, 400)

    async def test_resend_is_rate_limited_and_replaces_the_old_code(self):
        await self._register_user()
        old_otp = await self._request_otp()
        count = len(self.sent_codes)
        early = await self.client.post(
            "/api/auth/resend-otp",
            json={"email": "recover@example.test"},
        )
        self.assertEqual(early.status_code, 200)
        self.assertEqual(len(self.sent_codes), count)
        with auth._db() as conn:
            conn.execute(
                "UPDATE password_reset_rate_limits SET last_sent_at=? WHERE email_hash=?",
                (time.time() - auth.CODE_RESEND_SECONDS - 1, auth._email_hash("recover@example.test")),
            )
        resent = await self.client.post(
            "/api/auth/resend-otp",
            json={"email": "recover@example.test"},
        )
        self.assertEqual(resent.status_code, 200)
        new_otp = self.sent_codes[-1][2]
        self.assertNotEqual(old_otp, new_otp)
        old_code_check = await self.client.post(
            "/api/auth/verify-otp",
            json={"email": "recover@example.test", "otp": old_otp},
        )
        new_code_check = await self.client.post(
            "/api/auth/verify-otp",
            json={"email": "recover@example.test", "otp": new_otp},
        )
        self.assertEqual(old_code_check.status_code, 400)
        self.assertEqual(new_code_check.status_code, 200)

    async def test_reset_requests_are_limited_per_hour(self):
        await self._register_user()
        await self._request_otp()
        for _ in range(auth.MAX_RESET_REQUESTS_PER_HOUR - 1):
            with auth._db() as conn:
                conn.execute(
                    "UPDATE password_reset_rate_limits SET last_sent_at=? WHERE email_hash=?",
                    (time.time() - auth.CODE_RESEND_SECONDS - 1, auth._email_hash("recover@example.test")),
                )
            response = await self.client.post(
                "/api/auth/resend-otp",
                json={"email": "recover@example.test"},
            )
            self.assertEqual(response.status_code, 200)
        sent_count = len(self.sent_codes)
        with auth._db() as conn:
            conn.execute(
                "UPDATE password_reset_rate_limits SET last_sent_at=? WHERE email_hash=?",
                (time.time() - auth.CODE_RESEND_SECONDS - 1, auth._email_hash("recover@example.test")),
            )
        capped = await self.client.post(
            "/api/auth/resend-otp",
            json={"email": "recover@example.test"},
        )
        self.assertEqual(capped.status_code, 200)
        self.assertEqual(len(self.sent_codes), sent_count)

    async def test_password_mismatch_and_weak_password_are_rejected(self):
        await self._register_user()
        otp = await self._request_otp()
        verification = await self.client.post(
            "/api/auth/verify-otp",
            json={"email": "recover@example.test", "otp": otp},
        )
        reset_token = verification.json()["reset_token"]
        mismatch = await self.client.post(
            "/api/auth/reset-password",
            json={
                "reset_token": reset_token,
                "new_password": "StrongPass1!",
                "confirm_password": "DifferentPass2!",
            },
        )
        weak = await self.client.post(
            "/api/auth/reset-password",
            json={
                "reset_token": reset_token,
                "new_password": "WeakPass1",
                "confirm_password": "WeakPass1",
            },
        )
        self.assertEqual(mismatch.status_code, 400)
        self.assertEqual(weak.status_code, 400)

    def test_password_reset_email_template(self):
        with patch.object(auth.smtplib, "SMTP") as smtp_factory:
            self.email_patch.temp_original("recover@example.test", "Password reset", "123456")
        smtp_factory.return_value.__enter__.return_value.starttls.assert_called_once()
        message = smtp_factory.return_value.__enter__.return_value.send_message.call_args.args[0]
        self.assertEqual(message["Subject"], "DisasterGuard AI - Password Reset Verification Code")
        self.assertIn("Your verification code is: 123456", message.get_content())
        self.assertIn("This code expires in 5 minutes.", message.get_content())

    async def test_existing_account_can_verify_recovery_email(self):
        salt = secrets.token_bytes(16)
        conn = sqlite3.connect(self.db_path)
        conn.execute(
            "CREATE TABLE users (username TEXT PRIMARY KEY, salt TEXT NOT NULL, "
            "pw_hash TEXT NOT NULL, created_at REAL NOT NULL)"
        )
        conn.execute(
            "INSERT INTO users VALUES (?,?,?,?)",
            ("legacy_user", salt.hex(), auth._hash("old-password", salt), 1),
        )
        conn.commit()
        conn.close()
        with auth._db():
            pass
        login = await self.client.post(
            "/api/auth/login",
            json={"username": "legacy_user", "password": "old-password"},
        )
        self.assertEqual(login.status_code, 200)
        self.assertFalse(login.json()["email_verified"])

        request = await self.client.post(
            "/api/auth/recovery-email/request",
            json={"email": "legacy@example.test"},
        )
        self.assertEqual(request.status_code, 200)
        verify = await self.client.post(
            "/api/auth/recovery-email/verify",
            json={"code": self.sent_codes[-1][2]},
        )
        self.assertEqual(verify.status_code, 200)

        otp = await self._request_otp("legacy@example.test")
        verified = await self.client.post(
            "/api/auth/verify-otp",
            json={"email": "legacy@example.test", "otp": otp},
        )
        self.assertEqual(verified.status_code, 200)
        reset = await self.client.post(
            "/api/auth/reset-password",
            json={
                "reset_token": verified.json()["reset_token"],
                "new_password": "LegacyPass1!",
                "confirm_password": "LegacyPass1!",
            },
        )
        self.assertEqual(reset.status_code, 200)
