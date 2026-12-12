"""Cloud Multi-User Authentication, Subscription & Per-User MIDAS Manager (v6.5 — K-72).

Design:
  - Local PC Mode (`DL_CLOUD_MODE` unset / "0"): Zero friction, no login gate (preserves 100% local PC UX).
  - Cloud VPS Mode (`DL_CLOUD_MODE=1`):
      * Mandatory Email + Password login (`PBKDF2-HMAC-SHA256`, 200k iterations, random 16-byte salt).
      * Stateless HMAC-SHA256 signed `HttpOnly` cookie sessions (`dl_session`) — works seamlessly across
        multiple Uvicorn/Gunicorn workers!
      * Admin Subscription Portal (Admin role only): create/edit/suspend/delete subscribers, set expiry
        dates (`YYYY-MM-DD`), set per-user monthly AI query limits (`0` = unlimited for Admin), track usage.
      * Per-User MIDAS Civil NX `MAPI-Key` Vault: each subscriber stores ONLY their own MIDAS Civil NX
        `Base URL` (default `https://moa-engineers.midasit.com/civil`) and `MAPI-Key` (encrypted at rest
        using server secret; raw key is NEVER returned in JSON API responses).
      * Server AI API keys (`DEEPSEEK_API_KEY` / `GEMINI_API_KEY`) stay 100% server-side in `.env` and
        are NEVER exposed to any subscriber.
"""

from __future__ import annotations

import base64
from contextlib import contextmanager
import hashlib
import hmac
import html as _html
import json
import os
import secrets
import sqlite3
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx
from fastapi import HTTPException, Request

from app.app_paths import DATA_ROOT, ensure_runtime_dirs

SESSION_COOKIE_NAME = "dl_bridge_session"
SESSION_TTL_SECONDS = 14 * 24 * 3600  # 14 days
DEFAULT_MIDAS_CLOUD_URL = "https://moa-engineers.midasit.com/civil"

_DB_LOCK = threading.RLock()
_SECRET_CACHE: bytes | None = None


def is_cloud_mode() -> bool:
    return os.environ.get("DL_CLOUD_MODE", "").strip().lower() in ("1", "true", "yes", "on")


def get_admin_emails() -> set[str]:
    """Return normalized set of owner/admin emails authorized for Google & password Admin login."""
    out: set[str] = set()
    for raw in (os.environ.get("DL_ADMIN_EMAIL", ""), os.environ.get("DL_ADMIN_EMAILS", "")):
        for part in str(raw).split(","):
            em = part.strip().lower()
            if em and "@" in em:
                out.add(em)
    return out


def get_firebase_public_config() -> dict[str, Any]:
    """Return public Firebase Web SDK configuration (safe for browser Login page; never returns server secrets)."""
    api_key = os.environ.get("FIREBASE_API_KEY", "").strip()
    auth_domain = os.environ.get("FIREBASE_AUTH_DOMAIN", "").strip()
    project_id = os.environ.get("FIREBASE_PROJECT_ID", "").strip()
    app_id = os.environ.get("FIREBASE_APP_ID", "").strip()
    enabled = bool(api_key and auth_domain and project_id)
    return {
        "enabled": enabled,
        "apiKey": api_key if enabled else "",
        "authDomain": auth_domain if enabled else "",
        "projectId": project_id if enabled else "",
        "appId": app_id if enabled else "",
    }


def _auth_db_path() -> Path:
    ensure_runtime_dirs()
    return DATA_ROOT / "cloud_users.sqlite"


def _get_session_secret() -> bytes:
    """Return stable 32-byte server secret (env `DL_SESSION_SECRET`, else persistent file in DATA_ROOT)."""
    global _SECRET_CACHE
    env_sec = os.environ.get("DL_SESSION_SECRET", "").strip()
    if env_sec:
        return hashlib.sha256(env_sec.encode("utf-8")).digest()
    if _SECRET_CACHE is not None:
        return _SECRET_CACHE
    sec_file = DATA_ROOT / ".session_secret"
    ensure_runtime_dirs()
    if sec_file.is_file():
        raw = sec_file.read_text(encoding="utf-8").strip()
        if len(raw) >= 32:
            _SECRET_CACHE = hashlib.sha256(raw.encode("utf-8")).digest()
            return _SECRET_CACHE
    new_tok = secrets.token_hex(32)
    try:
        sec_file.write_text(new_tok, encoding="utf-8")
    except Exception:
        pass
    _SECRET_CACHE = hashlib.sha256(new_tok.encode("utf-8")).digest()
    return _SECRET_CACHE


# ---------------------------------------------------------------------------
# Password Hashing & Authenticated Stream Encryption (Stdlib-Only, Zero Deps)
# ---------------------------------------------------------------------------
def hash_password(password: str) -> str:
    pw = str(password or "")
    if len(pw) < 6:
        raise ValueError("Password must be at least 6 characters.")
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt, 200_000)
    return f"pbkdf2_sha256$200000${base64.urlsafe_b64encode(salt).decode()}${base64.urlsafe_b64encode(dk).decode()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        alg, iters_s, salt_b64, dk_b64 = str(stored).split("$", 3)
        if alg != "pbkdf2_sha256":
            return False
        salt = base64.urlsafe_b64decode(salt_b64.encode())
        expected = base64.urlsafe_b64decode(dk_b64.encode())
        actual = hashlib.pbkdf2_hmac("sha256", str(password or "").encode("utf-8"), salt, int(iters_s))
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def _keystream(secret: bytes, nonce: bytes, length: int) -> bytes:
    out = bytearray()
    ctr = 0
    while len(out) < length:
        blk = hmac.new(secret, nonce + ctr.to_bytes(4, "big"), hashlib.sha256).digest()
        out.extend(blk)
        ctr += 1
    return bytes(out[:length])


def encrypt_user_secret(plaintext: str) -> str:
    s = str(plaintext or "").strip()
    if not s:
        return ""
    sec = _get_session_secret()
    nonce = secrets.token_bytes(16)
    pt = s.encode("utf-8")
    ks = _keystream(sec, nonce, len(pt))
    ct = bytes(a ^ b for a, b in zip(pt, ks))
    tag = hmac.new(sec, b"enc|" + nonce + ct, hashlib.sha256).digest()[:16]
    return "v1:" + base64.urlsafe_b64encode(nonce + tag + ct).decode()


def decrypt_user_secret(token: str) -> str:
    t = str(token or "").strip()
    if not t:
        return ""
    if not t.startswith("v1:"):
        return t
    try:
        raw = base64.urlsafe_b64decode(t[3:].encode())
        nonce, tag, ct = raw[:16], raw[16:32], raw[32:]
        sec = _get_session_secret()
        exp_tag = hmac.new(sec, b"enc|" + nonce + ct, hashlib.sha256).digest()[:16]
        if not hmac.compare_digest(tag, exp_tag):
            return ""
        ks = _keystream(sec, nonce, len(ct))
        return bytes(a ^ b for a, b in zip(ct, ks)).decode("utf-8")
    except Exception:
        return ""


def _mask_secret(val: str) -> str:
    s = str(val or "").strip()
    if not s:
        return ""
    if len(s) <= 8:
        return "*" * len(s)
    return f"{s[:4]}...{s[-4:]}"


# ---------------------------------------------------------------------------
# Signed Stateless Session Cookies (Multi-Worker Safe)
# ---------------------------------------------------------------------------
def create_session_token(user_id: int, role: str, email: str) -> str:
    payload = {
        "uid": int(user_id),
        "role": str(role),
        "email": str(email),
        "exp": int(time.time()) + SESSION_TTL_SECONDS,
    }
    raw = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8")).decode()
    sig = hmac.new(_get_session_secret(), raw.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{raw}.{sig}"


def verify_session_token(token: str) -> dict[str, Any] | None:
    try:
        raw, sig = str(token or "").rsplit(".", 1)
        exp_sig = hmac.new(_get_session_secret(), raw.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, exp_sig):
            return None
        data = json.loads(base64.urlsafe_b64decode(raw.encode("utf-8")).decode("utf-8"))
        if int(data.get("exp", 0)) < int(time.time()):
            return None
        return data
    except Exception:
        return None


# ---------------------------------------------------------------------------
# SQLite User & Subscription Store
# ---------------------------------------------------------------------------
@contextmanager
def _conn() -> Any:
    con = sqlite3.connect(str(_auth_db_path()), timeout=15.0)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL;")
    try:
        yield con
    finally:
        con.close()


def init_auth_db() -> None:
    """Create schema and auto-bootstrap initial Admin account from env vars when in Cloud Mode."""
    with _DB_LOCK:
        with _conn() as con:
            con.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    full_name TEXT NOT NULL DEFAULT '',
                    company_name TEXT NOT NULL DEFAULT '',
                    role TEXT NOT NULL DEFAULT 'subscriber',
                    password_hash TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active',
                    expires_at TEXT NOT NULL DEFAULT '',
                    ai_monthly_limit INTEGER NOT NULL DEFAULT 250,
                    ai_used_month INTEGER NOT NULL DEFAULT 0,
                    ai_month_key TEXT NOT NULL DEFAULT '',
                    midas_base_url TEXT NOT NULL DEFAULT 'https://moa-engineers.midasit.com/civil',
                    midas_mapi_key_enc TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    last_login_at TEXT NOT NULL DEFAULT ''
                )
                """
            )
            # Bootstrap admin user from env vars (if provided and not yet created)
            adm_email = os.environ.get("DL_ADMIN_EMAIL", "").strip().lower()
            adm_pw = os.environ.get("DL_ADMIN_PASSWORD", "").strip()
            adm_name = os.environ.get("DL_ADMIN_NAME", "Administrator").strip()
            if adm_email and adm_pw:
                row = con.execute("SELECT id FROM users WHERE lower(email)=?", (adm_email,)).fetchone()
                if row is None:
                    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    con.execute(
                        """
                        INSERT INTO users (
                            email, full_name, company_name, role, password_hash, status,
                            expires_at, ai_monthly_limit, ai_used_month, ai_month_key,
                            midas_base_url, midas_mapi_key_enc, created_at
                        ) VALUES (?, ?, ?, 'admin', ?, 'active', '2099-12-31', 0, 0, ?, ?, '', ?)
                        """,
                        (
                            adm_email,
                            adm_name,
                            "Aaklan Infra Consultancy",
                            hash_password(adm_pw),
                            date.today().strftime("%Y-%m"),
                            DEFAULT_MIDAS_CLOUD_URL,
                            now_iso,
                        ),
                    )
            con.commit()


def _is_expired(expires_at: str) -> bool:
    s = str(expires_at or "").strip()
    if not s:
        return False
    try:
        exp_d = date.fromisoformat(s[:10])
        return date.today() > exp_d
    except Exception:
        return False


def _public_user_dict(row: sqlite3.Row | dict[str, Any]) -> dict[str, Any]:
    d = dict(row)
    cur_m = date.today().strftime("%Y-%m")
    ai_used = int(d.get("ai_used_month") or 0) if d.get("ai_month_key") == cur_m else 0
    raw_mk = decrypt_user_secret(str(d.get("midas_mapi_key_enc") or ""))
    return {
        "id": int(d["id"]),
        "email": str(d["email"]),
        "full_name": str(d.get("full_name") or ""),
        "company_name": str(d.get("company_name") or ""),
        "role": str(d.get("role") or "subscriber"),
        "status": str(d.get("status") or "active"),
        "expires_at": str(d.get("expires_at") or ""),
        "is_expired": _is_expired(str(d.get("expires_at") or "")) and str(d.get("role")) != "admin",
        "ai_monthly_limit": int(d.get("ai_monthly_limit") or 0),
        "ai_used_month": ai_used,
        "ai_month_key": cur_m,
        "midas_base_url": str(d.get("midas_base_url") or DEFAULT_MIDAS_CLOUD_URL),
        "midas_key_configured": bool(raw_mk),
        "midas_key_masked": _mask_secret(raw_mk),
        "created_at": str(d.get("created_at") or ""),
        "last_login_at": str(d.get("last_login_at") or ""),
    }


def authenticate_user(email: str, password: str) -> dict[str, Any]:
    init_auth_db()
    em = str(email or "").strip().lower()
    if not em or not password:
        raise HTTPException(status_code=401, detail="Email and password are required.")
    with _DB_LOCK:
        with _conn() as con:
            row = con.execute("SELECT * FROM users WHERE lower(email)=?", (em,)).fetchone()
            if row is None or not verify_password(password, str(row["password_hash"])):
                raise HTTPException(status_code=401, detail="Invalid email or password.")
            if str(row["status"]) != "active":
                raise HTTPException(status_code=403, detail="Your subscription account is suspended. Contact administrator.")
            if str(row["role"]) != "admin" and _is_expired(str(row["expires_at"])):
                raise HTTPException(status_code=403, detail=f"Your subscription expired on {row['expires_at']}. Contact administrator to renew.")
            now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            con.execute("UPDATE users SET last_login_at=? WHERE id=?", (now_iso, int(row["id"])))
            con.commit()
            row2 = con.execute("SELECT * FROM users WHERE id=?", (int(row["id"]),)).fetchone()
            return _public_user_dict(row2)


def authenticate_firebase_id_token(id_token: str) -> dict[str, Any]:
    """Verify Firebase Google ID Token via Google Identity Toolkit and resolve Admin/Subscriber access."""
    init_auth_db()
    fb = get_firebase_public_config()
    if not fb["enabled"]:
        raise HTTPException(status_code=503, detail="Firebase Google Authentication is not configured on this server.")
    tok = str(id_token or "").strip()
    if not tok or tok.count(".") != 2:
        raise HTTPException(status_code=401, detail="Invalid Firebase authentication token.")

    # Quick structural JWT claim check before network verification
    try:
        p_b64 = tok.split(".")[1]
        p_b64 += "=" * (-len(p_b64) % 4)
        claims = json.loads(base64.urlsafe_b64decode(p_b64.encode("utf-8")).decode("utf-8"))
        if str(claims.get("aud") or "") != fb["projectId"]:
            raise HTTPException(status_code=401, detail="Token project audience mismatch.")
        if int(claims.get("exp") or 0) < int(time.time()):
            raise HTTPException(status_code=401, detail="Firebase login token expired. Please try again.")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=401, detail="Malformed Firebase ID token.")

    # Authoritative server-side verification with Google Identity Toolkit
    try:
        r = httpx.post(
            f"https://identitytoolkit.googleapis.com/v1/accounts:lookup?key={fb['apiKey']}",
            json={"idToken": tok},
            timeout=10.0,
        )
        if r.status_code != 200:
            raise HTTPException(status_code=401, detail="Google sign-in verification failed. Please sign in again.")
        users_list = (r.json() or {}).get("users") or []
        if not users_list:
            raise HTTPException(status_code=401, detail="Google account not verified.")
        gu = users_list[0]
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Could not verify Google token with Firebase: {exc}")

    email = str(gu.get("email") or "").strip().lower()
    if not email:
        raise HTTPException(status_code=401, detail="Google account did not provide an email address.")
    if gu.get("emailVerified") is False:
        raise HTTPException(status_code=403, detail="Please verify your Google email address first.")
    display_name = str(gu.get("displayName") or email.split("@")[0]).strip()

    admin_emails = get_admin_emails()
    is_owner_admin = email in admin_emails
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    with _DB_LOCK:
        with _conn() as con:
            row = con.execute("SELECT * FROM users WHERE lower(email)=?", (email,)).fetchone()
            if row is None:
                if is_owner_admin:
                    cur = con.execute(
                        """
                        INSERT INTO users (
                            email, full_name, company_name, role, password_hash, status,
                            expires_at, ai_monthly_limit, ai_used_month, ai_month_key,
                            midas_base_url, midas_mapi_key_enc, created_at, last_login_at
                        ) VALUES (?, ?, 'Aaklan Infra Consultancy', 'admin', ?, 'active', '2099-12-31', 0, 0, ?, ?, '', ?, ?)
                        """,
                        (email, display_name, hash_password(secrets.token_urlsafe(24)), date.today().strftime("%Y-%m"), DEFAULT_MIDAS_CLOUD_URL, now_iso, now_iso),
                    )
                    con.commit()
                    row2 = con.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone()
                    return _public_user_dict(row2)
                # New non-admin Google user -> record as PENDING so Admin can approve in 1 click!
                con.execute(
                    """
                    INSERT INTO users (
                        email, full_name, company_name, role, password_hash, status,
                        expires_at, ai_monthly_limit, ai_used_month, ai_month_key,
                        midas_base_url, midas_mapi_key_enc, created_at, last_login_at
                    ) VALUES (?, ?, '', 'subscriber', ?, 'pending', '', 250, 0, ?, ?, '', ?, '')
                    """,
                    (email, display_name, hash_password(secrets.token_urlsafe(24)), date.today().strftime("%Y-%m"), DEFAULT_MIDAS_CLOUD_URL, now_iso),
                )
                con.commit()
                raise HTTPException(
                    status_code=403,
                    detail=f"Your Google account ({email}) has been registered and is awaiting subscription activation. Please contact contact@aakalaninfra.com.",
                )

            # Existing account
            uid = int(row["id"])
            if is_owner_admin and (str(row["role"]) != "admin" or str(row["status"]) != "active"):
                con.execute("UPDATE users SET role='admin', status='active', expires_at='2099-12-31', ai_monthly_limit=0, last_login_at=? WHERE id=?", (now_iso, uid))
                con.commit()
                row2 = con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
                return _public_user_dict(row2)

            st = str(row["status"])
            if st == "pending":
                raise HTTPException(
                    status_code=403,
                    detail=f"Your Google account ({email}) is pending subscription approval. Contact contact@aakalaninfra.com to activate.",
                )
            if st != "active":
                raise HTTPException(status_code=403, detail="Your subscription account is suspended. Contact administrator.")
            if str(row["role"]) != "admin" and _is_expired(str(row["expires_at"])):
                raise HTTPException(status_code=403, detail=f"Your subscription expired on {row['expires_at']}. Contact administrator to renew.")

            upd_name = str(row["full_name"] or "").strip() or display_name
            con.execute("UPDATE users SET full_name=?, last_login_at=? WHERE id=?", (upd_name, now_iso, uid))
            con.commit()
            row2 = con.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
            return _public_user_dict(row2)


def render_cloud_login_page() -> str:
    """Instant, zero-flash standalone Cloud Login Page with Firebase Google Sign-In + Email/Password."""
    fb = get_firebase_public_config()
    fb_json = json.dumps(fb)
    google_btn_html = (
        '<button type="button" class="dl-g-btn" id="dl-google-btn">'
        '<svg width="18" height="18" viewBox="0 0 48 48"><path fill="#EA4335" d="M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"/><path fill="#4285F4" d="M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"/><path fill="#FBBC05" d="M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"/><path fill="#34A853" d="M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"/></svg>'
        '<span>Continue with Google</span>'
        '</button>'
        '<div class="dl-sep"><span>or sign in with email</span></div>'
        if fb["enabled"]
        else ""
    )
    fb_scripts = (
        '<script src="https://www.gstatic.com/firebasejs/10.14.1/firebase-app-compat.js"></script>\n'
        '<script src="https://www.gstatic.com/firebasejs/10.14.1/firebase-auth-compat.js"></script>\n'
        if fb["enabled"]
        else ""
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="icon" href="/favicon.ico?v=6.30.0">
<title>Design Line Smart Bridge — Cloud Sign In</title>
<style>
  *{{box-sizing:border-box}}
  body{{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:20px;background:linear-gradient(135deg,#0b2239 0%,#0f5156 52%,#0b2239 100%);font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;color:#0f172a}}
  .card{{width:100%;max-width:430px;background:#fff;border-radius:16px;box-shadow:0 24px 64px rgba(0,0,0,.38);overflow:hidden;border:1px solid rgba(255,255,255,.18)}}
  .hd{{background:#0f2b46;color:#fff;padding:24px 24px 20px;text-align:center}}
  .hd h1{{margin:0;font-size:19px;font-weight:800;letter-spacing:.2px}}
  .hd p{{margin:6px 0 0;font-size:12px;color:#99f6e4}}
  .bd{{padding:22px 24px 20px}}
  .err{{display:none;margin:0 0 13px;padding:10px 12px;border-radius:8px;background:#fee2e2;color:#991b1b;font-size:12.5px;font-weight:600;line-height:1.4}}
  .okmsg{{display:none;margin:0 0 13px;padding:10px 12px;border-radius:8px;background:#fef3c7;color:#92400e;font-size:12.5px;font-weight:600;line-height:1.4}}
  .dl-g-btn{{width:100%;display:flex;align-items:center;justify-content:center;gap:10px;padding:11px 14px;border:1px solid #cbd5e1;border-radius:9px;background:#fff;color:#0f172a;font-size:14px;font-weight:700;cursor:pointer;transition:.15s;box-shadow:0 1px 2px rgba(0,0,0,.05)}}
  .dl-g-btn:hover{{background:#f8fafc;border-color:#94a3b8}}
  .dl-g-btn:disabled{{opacity:.65;cursor:not-allowed}}
  .dl-sep{{display:flex;align-items:center;text-align:center;margin:15px 0 13px;color:#94a3b8;font-size:11.5px;font-weight:600}}
  .dl-sep::before,.dl-sep::after{{content:"";flex:1;border-bottom:1px solid #e2e8f0}}
  .dl-sep span{{padding:0 10px}}
  .fld{{margin-bottom:12px}}
  .fld label{{display:block;font-size:12px;font-weight:700;color:#334155;margin-bottom:5px}}
  .fld input{{width:100%;padding:10px 12px;border:1px solid #cbd5e1;border-radius:8px;font-size:13.5px;color:#0f172a;background:#f8fafc}}
  .fld input:focus{{outline:none;border-color:#0f766e;background:#fff;box-shadow:0 0 0 3px rgba(15,118,110,.14)}}
  .btn{{width:100%;padding:11px 14px;border:none;border-radius:9px;background:#0f766e;color:#fff;font-size:14px;font-weight:700;cursor:pointer;transition:.15s}}
  .btn:hover{{background:#0d635c}}
  .btn:disabled{{opacity:.65;cursor:not-allowed}}
  .ft{{padding:12px 20px 16px;text-align:center;font-size:11.5px;color:#64748b;border-top:1px solid #e2e8f0;background:#f8fafc;line-height:1.45}}
</style>
{fb_scripts}
</head>
<body>
<div class="card">
  <div class="hd">
    <h1>Design Line Smart Bridge</h1>
    <p>Design Line Consultancy Services Pvt Ltd &middot; IRC / MIDAS Civil NX / AutoCAD Cloud</p>
  </div>
  <div class="bd">
    <div class="err" id="err"></div>
    <div class="okmsg" id="okmsg"></div>
    {google_btn_html}
    <form id="login-form">
      <div class="fld">
        <label for="em">Subscriber Email</label>
        <input type="email" id="em" name="subscriber_email" required autocomplete="email" placeholder="engineer@company.com">
      </div>
      <div class="fld">
        <label for="pw">Password</label>
        <input type="password" id="pw" name="subscriber_password" required autocomplete="current-password" placeholder="Enter your password">
      </div>
      <button type="submit" class="btn" id="submit-btn">Sign In</button>
    </form>
  </div>
  <div class="ft">
    Connect your own MIDAS Civil NX license securely after login.<br>
    Subscriptions &amp; Support: <b>contact@aakalaninfra.com</b>
  </div>
</div>
<script>
const FB_CFG = {fb_json};
const errEl = document.getElementById("err");
const okEl = document.getElementById("okmsg");
function showMsg(txt, isWarn) {{
  errEl.style.display = "none"; okEl.style.display = "none";
  const t = isWarn ? okEl : errEl;
  t.textContent = txt; t.style.display = "block";
}}
// Clear browser password-manager autofill if it accidentally filled MIDAS URL into Subscriber Email
setTimeout(() => {{
  const emEl = document.getElementById("em");
  const pwEl = document.getElementById("pw");
  if (emEl && /^https?:\\/\\//i.test((emEl.value || "").trim())) {{
    emEl.value = "";
    if (pwEl) pwEl.value = "";
  }}
}}, 120);
const gBtn = document.getElementById("dl-google-btn");
if (gBtn && FB_CFG.enabled && typeof firebase !== "undefined") {{
  if (!firebase.apps.length) firebase.initializeApp(FB_CFG);
  const oldHtml = gBtn.innerHTML;
  async function completeFirebaseUser(user) {{
    const idToken = await user.getIdToken(true);
    const r = await fetch("/api/auth/firebase", {{
      method: "POST",
      headers: {{ "Content-Type": "application/json" }},
      body: JSON.stringify({{ id_token: idToken }})
    }});
    const j = await r.json().catch(() => ({{}}));
    if (!r.ok) {{
      showMsg(j.detail || ("Sign-in failed (HTTP " + r.status + ")"), r.status === 403);
      gBtn.disabled = false; gBtn.innerHTML = oldHtml;
      return;
    }}
    window.location.replace("/");
  }}
  // Handle return from signInWithRedirect seamlessly (used when browser blocks popups)
  if (sessionStorage.getItem("dl_fb_redir") === "1") {{
    gBtn.disabled = true;
    gBtn.textContent = "Completing Google Sign-In...";
  }}
  firebase.auth().getRedirectResult().then(async (res) => {{
    sessionStorage.removeItem("dl_fb_redir");
    if (res && res.user) {{
      gBtn.disabled = true;
      gBtn.textContent = "Verifying subscription...";
      await completeFirebaseUser(res.user);
    }} else if (gBtn.disabled) {{
      gBtn.disabled = false; gBtn.innerHTML = oldHtml;
    }}
  }}).catch((e) => {{
    sessionStorage.removeItem("dl_fb_redir");
    gBtn.disabled = false; gBtn.innerHTML = oldHtml;
    if (e && e.message) showMsg(e.message, false);
  }});
  gBtn.onclick = async () => {{
    errEl.style.display = "none"; okEl.style.display = "none";
    gBtn.disabled = true;
    gBtn.textContent = "Connecting to Google...";
    const provider = new firebase.auth.GoogleAuthProvider();
    provider.setCustomParameters({{ prompt: "select_account" }});
    try {{
      const cred = await firebase.auth().signInWithPopup(provider);
      await completeFirebaseUser(cred.user);
    }} catch (e) {{
      const code = (e && e.code) ? String(e.code) : "";
      let m = (e && e.message) ? e.message : "Google Sign-In cancelled.";
      // Seamless automatic redirect fallback when browser/webview/COOP blocks popups!
      if (
        code === "auth/popup-blocked" ||
        code === "auth/operation-not-supported-in-this-environment" ||
        (code === "auth/cancelled-popup-request" && /popup/i.test(m))
      ) {{
        try {{
          sessionStorage.setItem("dl_fb_redir", "1");
          gBtn.textContent = "Redirecting to Google...";
          await firebase.auth().signInWithRedirect(provider);
          return;
        }} catch (e2) {{
          sessionStorage.removeItem("dl_fb_redir");
          m = (e2 && e2.message) ? e2.message : m;
        }}
      }}
      if (code === "auth/unauthorized-domain") {{
        m = "Domain not yet authorized in Firebase Console: add '" + window.location.hostname + "' under Authentication -> Settings -> Authorized domains.";
      }}
      showMsg(m, false);
      gBtn.disabled = false; gBtn.innerHTML = oldHtml;
    }}
  }};
}}
document.getElementById("login-form").onsubmit = async (ev) => {{
  ev.preventDefault();
  const btn = document.getElementById("submit-btn");
  errEl.style.display = "none"; okEl.style.display = "none";
  btn.disabled = true; btn.textContent = "Signing in...";
  try {{
    const r = await fetch("/api/auth/login", {{
      method: "POST",
      headers: {{ "Content-Type": "application/json" }},
      body: JSON.stringify({{
        email: document.getElementById("em").value.trim(),
        password: document.getElementById("pw").value
      }})
    }});
    const j = await r.json().catch(() => ({{}}));
    if (!r.ok) {{
      showMsg(j.detail || ("Sign-in failed (HTTP " + r.status + ")"), false);
      btn.disabled = false; btn.textContent = "Sign In";
      return;
    }}
    window.location.replace("/");
  }} catch (e) {{
    showMsg(e.message || "Network error", false);
    btn.disabled = false; btn.textContent = "Sign In";
  }}
}};
</script>
</body>
</html>"""


def get_user_by_id(user_id: int) -> dict[str, Any] | None:
    init_auth_db()
    with _DB_LOCK:
        with _conn() as con:
            row = con.execute("SELECT * FROM users WHERE id=?", (int(user_id),)).fetchone()
            return _public_user_dict(row) if row is not None else None


def get_user_by_email(email: str) -> dict[str, Any] | None:
    em = str(email or "").strip().lower()
    if not em or "@" not in em:
        return None
    init_auth_db()
    with _DB_LOCK:
        with _conn() as con:
            row = con.execute("SELECT * FROM users WHERE lower(email)=?", (em,)).fetchone()
            return _public_user_dict(row) if row is not None else None


def get_user_midas_credentials(user_id: int) -> tuple[str, str]:
    """Server-internal helper returning `(base_url, raw_mapi_key)` for a specific user (NEVER log/return raw!)."""
    init_auth_db()
    with _DB_LOCK:
        with _conn() as con:
            row = con.execute("SELECT midas_base_url, midas_mapi_key_enc FROM users WHERE id=?", (int(user_id),)).fetchone()
            if row is None:
                return DEFAULT_MIDAS_CLOUD_URL, ""
            url = str(row["midas_base_url"] or DEFAULT_MIDAS_CLOUD_URL).strip()
            key = decrypt_user_secret(str(row["midas_mapi_key_enc"] or ""))
            return url, key


def update_user_midas_credentials(user_id: int, base_url: str | None = None, mapi_key: str | None = None, clear_key: bool = False) -> dict[str, Any]:
    init_auth_db()
    with _DB_LOCK:
        with _conn() as con:
            row = con.execute("SELECT * FROM users WHERE id=?", (int(user_id),)).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="User not found.")
            new_url = str(base_url or row["midas_base_url"] or DEFAULT_MIDAS_CLOUD_URL).strip()
            if not new_url.startswith(("http://", "https://")):
                new_url = "https://" + new_url
            new_enc = str(row["midas_mapi_key_enc"] or "")
            if clear_key:
                new_enc = ""
            elif mapi_key is not None and str(mapi_key).strip():
                new_enc = encrypt_user_secret(str(mapi_key).strip())
            con.execute("UPDATE users SET midas_base_url=?, midas_mapi_key_enc=? WHERE id=?", (new_url, new_enc, int(user_id)))
            con.commit()
            row2 = con.execute("SELECT * FROM users WHERE id=?", (int(user_id),)).fetchone()
            return _public_user_dict(row2)


def check_and_consume_ai_quota(user: dict[str, Any] | None) -> dict[str, Any]:
    """Enforce monthly per-user AI limit in Cloud Mode (Admin = unlimited)."""
    if not is_cloud_mode() or not user:
        return {"ok": True, "unlimited": True}
    if user.get("role") == "admin":
        return {"ok": True, "unlimited": True}
    uid = int(user["id"])
    cur_m = date.today().strftime("%Y-%m")
    with _DB_LOCK:
        with _conn() as con:
            row = con.execute("SELECT status, expires_at, ai_monthly_limit, ai_used_month, ai_month_key FROM users WHERE id=?", (uid,)).fetchone()
            if row is None or str(row["status"]) != "active":
                raise HTTPException(status_code=403, detail="Account inactive.")
            if _is_expired(str(row["expires_at"])):
                raise HTTPException(status_code=403, detail="Subscription expired. Please renew to continue using AI.")
            lim = int(row["ai_monthly_limit"] or 0)
            used = int(row["ai_used_month"] or 0) if str(row["ai_month_key"]) == cur_m else 0
            if lim > 0 and used >= lim:
                raise HTTPException(
                    status_code=429,
                    detail=f"Monthly AI quota reached ({used}/{lim} queries for {cur_m}). Contact administrator to increase limit.",
                )
            con.execute("UPDATE users SET ai_used_month=?, ai_month_key=? WHERE id=?", (used + 1, cur_m, uid))
            con.commit()
            return {"ok": True, "used": used + 1, "limit": lim, "month": cur_m}


# ---------------------------------------------------------------------------
# Admin User & Subscription CRUD
# ---------------------------------------------------------------------------
def admin_list_users() -> list[dict[str, Any]]:
    init_auth_db()
    with _DB_LOCK:
        with _conn() as con:
            rows = con.execute("SELECT * FROM users ORDER BY role='admin' DESC, id ASC").fetchall()
            return [_public_user_dict(r) for r in rows]


def admin_create_user(payload: dict[str, Any]) -> dict[str, Any]:
    init_auth_db()
    em = str(payload.get("email") or "").strip().lower()
    pw = str(payload.get("password") or "").strip()
    if not em or "@" not in em:
        raise ValueError("Valid email address is required.")
    if pw and len(pw) < 6:
        raise ValueError("Password must be at least 6 characters (or leave blank for Google Sign-In only).")
    pw_to_hash = pw if pw else secrets.token_urlsafe(24)
    full_name = str(payload.get("full_name") or em.split("@")[0]).strip()
    company = str(payload.get("company_name") or "").strip()
    role = "admin" if str(payload.get("role") or "").strip().lower() == "admin" else "subscriber"
    exp = str(payload.get("expires_at") or (date.today() + timedelta(days=365)).isoformat()).strip()[:10]
    ai_lim = int(payload.get("ai_monthly_limit") if payload.get("ai_monthly_limit") is not None else (0 if role == "admin" else 250))
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with _DB_LOCK:
        with _conn() as con:
            try:
                cur = con.execute(
                    """
                    INSERT INTO users (
                        email, full_name, company_name, role, password_hash, status,
                        expires_at, ai_monthly_limit, ai_used_month, ai_month_key,
                        midas_base_url, midas_mapi_key_enc, created_at
                    ) VALUES (?, ?, ?, ?, ?, 'active', ?, ?, 0, ?, ?, '', ?)
                    """,
                    (em, full_name, company, role, hash_password(pw_to_hash), exp, max(0, ai_lim), date.today().strftime("%Y-%m"), DEFAULT_MIDAS_CLOUD_URL, now_iso),
                )
                con.commit()
                row = con.execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone()
                return _public_user_dict(row)
            except sqlite3.IntegrityError:
                raise ValueError(f"User with email '{em}' already exists.")


def admin_update_user(user_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    init_auth_db()
    with _DB_LOCK:
        with _conn() as con:
            row = con.execute("SELECT * FROM users WHERE id=?", (int(user_id),)).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="User not found.")
            full_name = str(payload.get("full_name") if payload.get("full_name") is not None else row["full_name"]).strip()
            company = str(payload.get("company_name") if payload.get("company_name") is not None else row["company_name"]).strip()
            status = str(payload.get("status") or row["status"]).strip().lower()
            if status not in ("active", "suspended", "pending"):
                status = str(row["status"])
            exp = str(payload.get("expires_at") if payload.get("expires_at") is not None else row["expires_at"]).strip()[:10]
            ai_lim = int(payload.get("ai_monthly_limit") if payload.get("ai_monthly_limit") is not None else row["ai_monthly_limit"])
            pw_hash = str(row["password_hash"])
            if payload.get("new_password") and str(payload["new_password"]).strip():
                pw_hash = hash_password(str(payload["new_password"]).strip())
            ai_used = 0 if payload.get("reset_ai_usage") else int(row["ai_used_month"] or 0)
            con.execute(
                "UPDATE users SET full_name=?, company_name=?, status=?, expires_at=?, ai_monthly_limit=?, ai_used_month=?, password_hash=? WHERE id=?",
                (full_name, company, status, exp, max(0, ai_lim), ai_used, pw_hash, int(user_id)),
            )
            con.commit()
            row2 = con.execute("SELECT * FROM users WHERE id=?", (int(user_id),)).fetchone()
            return _public_user_dict(row2)


def admin_delete_user(user_id: int, actor_id: int) -> dict[str, Any]:
    init_auth_db()
    if int(user_id) == int(actor_id):
        raise ValueError("Cannot delete your own active admin account.")
    with _DB_LOCK:
        with _conn() as con:
            con.execute("DELETE FROM users WHERE id=?", (int(user_id),))
            con.commit()
    return {"ok": True, "deleted_id": int(user_id)}


# ---------------------------------------------------------------------------
# Request Authentication Helpers
# ---------------------------------------------------------------------------
def get_optional_cloud_user(request: Request) -> dict[str, Any] | None:
    if not is_cloud_mode():
        return None
    tok = request.cookies.get(SESSION_COOKIE_NAME) or ""
    if not tok:
        auth_h = request.headers.get("authorization") or ""
        if auth_h.lower().startswith("bearer "):
            tok = auth_h[7:].strip()
    if not tok:
        return None
    claims = verify_session_token(tok)
    if not claims:
        return None
    u = get_user_by_id(int(claims["uid"]))
    if not u or u["status"] != "active" or u["is_expired"]:
        return None
    return u


def require_cloud_user(request: Request) -> dict[str, Any] | None:
    """In Cloud Mode, enforce active login; in Local PC Mode, return None cleanly."""
    if not is_cloud_mode():
        return None
    u = get_optional_cloud_user(request)
    if u is None:
        raise HTTPException(status_code=401, detail="Please sign in to access Design Line Smart Bridge Cloud.")
    return u


def require_cloud_admin(request: Request) -> dict[str, Any]:
    u = require_cloud_user(request)
    if u is None:
        raise HTTPException(status_code=403, detail="Admin panel is active in Cloud VPS mode.")
    if u.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Administrator privileges required.")
    return u
