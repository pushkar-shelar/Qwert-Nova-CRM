"""Admin-only authentication (ID/Password + Google Sign-In) compatible with Project 1A's portal_users."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from typing import Any

import httpx
from fastapi import HTTPException, Request, Response
from pydantic import BaseModel, Field

from .db import database_url, get_pg_conn, load_env

load_env()

ADMIN_COOKIE = "qn_crm_admin"
SESSION_SECONDS = 8 * 3600
_LOGIN_WINDOW_SECONDS = 15 * 60
_MAX_LOGIN_ATTEMPTS = 10
_FAILED_LOGINS: dict[str, list[float]] = {}


def _client_key(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return fwd or (request.client.host if request.client else "unknown")


def check_login_rate_limit(request: Request) -> None:
    key = _client_key(request)
    now = time.monotonic()
    recent = [t for t in _FAILED_LOGINS.get(key, []) if (now - t) < _LOGIN_WINDOW_SECONDS]
    _FAILED_LOGINS[key] = recent
    if len(recent) >= _MAX_LOGIN_ATTEMPTS:
        raise HTTPException(status_code=429, detail="Too many failed login attempts. Try again in 15 minutes.")


def record_login_failure(request: Request) -> None:
    key = _client_key(request)
    now = time.monotonic()
    recent = [t for t in _FAILED_LOGINS.get(key, []) if (now - t) < _LOGIN_WINDOW_SECONDS]
    recent.append(now)
    _FAILED_LOGINS[key] = recent


def clear_login_failures(request: Request) -> None:
    _FAILED_LOGINS.pop(_client_key(request), None)


def _session_secret() -> str:
    return os.getenv("QN_SESSION_SECRET", "").strip() or os.getenv("SESSION_SECRET", "").strip() or "dev-change-me-crm-secret"


def _secure_cookie() -> bool:
    return os.getenv("QN_SECURE_COOKIE", "0").strip() == "1"


def _admin_user() -> str:
    return os.getenv("QN_ADMIN_USER", "admin").strip()


def _admin_password() -> str:
    return os.getenv("QN_ADMIN_PASSWORD", "demo-change-me")


def _admin_emails() -> set[str]:
    raw = os.getenv("QN_ADMIN_EMAILS", "")
    return {e.strip().lower() for e in raw.split(",") if e.strip()}


def google_client_id() -> str:
    return os.getenv("GOOGLE_CLIENT_ID", "").strip()


class AdminLoginRequest(BaseModel):
    identifier: str = Field(default="", max_length=254)
    username: str = Field(default="", max_length=254)
    password: str = Field(..., min_length=1, max_length=256)


class GoogleAuthRequest(BaseModel):
    credential: str = Field(..., min_length=10, max_length=4096)


def verify_password(password: str, stored: str) -> bool:
    """Verify PBKDF2-SHA256 hash matching Project 1A's portal_users format."""
    try:
        alg, salt, dk_hex = stored.split("$")
        if alg != "pbkdf2_sha256":
            return False
        candidate = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120_000).hex()
        return hmac.compare_digest(candidate, dk_hex)
    except ValueError:
        return False


def _sign(value: str) -> str:
    return hmac.new(_session_secret().encode(), value.encode(), hashlib.sha256).hexdigest()


def make_admin_token(email: str, name: str, username: str = "", picture: str = "") -> str:
    payload = {
        "exp": int(time.time()) + SESSION_SECONDS,
        "nonce": secrets.token_hex(16),
        "role": "admin",
        "email": email,
        "name": name,
        "username": username,
        "picture": picture,
    }
    encoded = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    return f"{encoded}.{_sign(encoded)}"


def read_admin_session(request: Request) -> dict[str, Any] | None:
    token = request.cookies.get(ADMIN_COOKIE, "")
    if not token or "." not in token:
        return None
    try:
        encoded, signature = token.split(".", 1)
        if not hmac.compare_digest(signature, _sign(encoded)):
            return None
        padded = encoded + "=" * (-len(encoded) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded).decode())
        if int(data.get("exp", 0)) <= time.time() or data.get("role") != "admin":
            return None
        return data
    except (ValueError, TypeError, json.JSONDecodeError):
        return None


def _is_https(request: Request) -> bool:
    return request.url.scheme == "https" or request.headers.get("x-forwarded-proto", "").lower() == "https"


def set_admin_cookie(response: Response, request: Request, email: str, name: str, username: str = "", picture: str = "") -> None:
    token = make_admin_token(email=email, name=name, username=username, picture=picture)
    response.set_cookie(
        ADMIN_COOKIE,
        token,
        httponly=True,
        samesite="lax",
        secure=_secure_cookie() and _is_https(request),
        max_age=SESSION_SECONDS,
    )


def clear_admin_cookie(response: Response, request: Request) -> None:
    response.delete_cookie(ADMIN_COOKIE, httponly=True, samesite="lax", secure=_secure_cookie() and _is_https(request))


def session_response(sess: dict[str, Any] | None) -> dict[str, Any]:
    if not sess:
        return {"authenticated": False, "role": None, "email": "", "name": "", "username": "", "picture": ""}
    return {
        "authenticated": True,
        "role": "admin",
        "email": sess.get("email", ""),
        "name": sess.get("name", ""),
        "username": sess.get("username", ""),
        "picture": sess.get("picture", ""),
    }


def admin_required(request: Request) -> dict[str, Any]:
    sess = read_admin_session(request)
    if not sess:
        raise HTTPException(status_code=401, detail="Admin sign-in required")
    return sess


def _lookup_portal_user(identifier: str | None = None, email: str | None = None) -> dict[str, Any] | None:
    """Look up user in Project 1A's Supabase `portal_users` table when DATABASE_URL is configured."""
    url = database_url()
    if not url:
        return None
    try:
        with get_pg_conn(url) as conn:
            exists = conn.execute(
                "SELECT 1 FROM information_schema.tables WHERE table_schema = 'public' AND table_name = 'portal_users'"
            ).fetchone()
            if not exists:
                return None
            if email is not None:
                row = conn.execute(
                    "SELECT username, email, full_name, password_hash, role FROM portal_users WHERE LOWER(email) = LOWER(%s) LIMIT 1",
                    (email.strip(),),
                ).fetchone()
            elif identifier is not None:
                ident = identifier.strip()
                row = conn.execute(
                    "SELECT username, email, full_name, password_hash, role FROM portal_users "
                    "WHERE LOWER(username) = LOWER(%s) OR LOWER(email) = LOWER(%s) LIMIT 1",
                    (ident, ident),
                ).fetchone()
            else:
                return None
            return dict(row) if row else None
    except Exception:
        return None


def verify_google_id_token(credential: str) -> dict[str, str]:
    client_id = google_client_id()
    if not client_id:
        raise HTTPException(status_code=503, detail="Google Sign-In is not configured on the server")
    try:
        resp = httpx.get("https://oauth2.googleapis.com/tokeninfo", params={"id_token": credential}, timeout=8.0)
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Unable to reach Google token verification service")
    if resp.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid Google credential")
    info = resp.json()
    if info.get("aud") != client_id or info.get("email_verified") not in (True, "true"):
        raise HTTPException(status_code=401, detail="Google credential failed verification")
    email = (info.get("email") or "").strip().lower()
    if not email:
        raise HTTPException(status_code=401, detail="Google account email missing")
    return {
        "email": email,
        "name": (info.get("name") or email.split("@")[0]).strip(),
        "picture": (info.get("picture") or "").strip(),
    }


def authenticate_admin_credentials(identifier: str, password: str) -> dict[str, str]:
    ident = identifier.strip()
    if not ident:
        raise HTTPException(status_code=401, detail="Invalid admin credentials")

    admin_u = _admin_user()
    admin_p = _admin_password()
    if secrets.compare_digest(ident.encode(), admin_u.encode()) and secrets.compare_digest(password.encode(), admin_p.encode()):
        return {"email": admin_u, "name": "Admin", "username": admin_u, "picture": ""}

    row = _lookup_portal_user(identifier=ident)
    if row and verify_password(password, row["password_hash"]):
        if row["role"] != "admin" and row["email"].lower() not in _admin_emails():
            raise HTTPException(status_code=403, detail="Only admin accounts can sign in")
        return {
            "email": row["email"],
            "name": row["full_name"] or row["username"],
            "username": row["username"],
            "picture": "",
        }

    raise HTTPException(status_code=401, detail="Invalid admin credentials")


def authenticate_admin_google(credential: str) -> dict[str, str]:
    info = verify_google_id_token(credential)
    email = info["email"]
    name = info["name"]
    picture = info["picture"]
    username = ""

    authorized = email in _admin_emails()
    row = _lookup_portal_user(email=email)
    if row:
        if row["role"] == "admin":
            authorized = True
        name = row["full_name"] or name
        username = row["username"]

    if not authorized:
        raise HTTPException(status_code=403, detail="This Google account does not have admin access")

    return {"email": email, "name": name, "username": username, "picture": picture}
