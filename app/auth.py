"""Shared-password login for the serverless studio (ADR-0033): a login page and a signed session cookie.

The Lightsail server keeps Caddy basic_auth in front of the app, so this stays off there (BASIC_AUTH_HASH unset).
The stored value is a PBKDF2-SHA256 hash, never the password:

    pbkdf2_sha256$<iterations>$<salt hex>$<hash hex>

Make one with `python -I -m app.auth <password-file>` (prints only the hash).

- GET /login shows the page; POST /api/login checks the password and sets `studio_session` (HttpOnly, Secure,
  SameSite=Lax, 12 h). The cookie is an expiry time signed with a key derived from the stored hash, so changing the
  password signs everyone out. No server-side session store is needed (Lambda instances come and go).
- Without a session, pages redirect to /login and /api/* answers 401 with `X-Login-Required: 1`.
- HTTP Basic with user `admin` still works for scripts and health checks.
"""
from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import hmac
import html
import secrets
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, quote

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

ITERATIONS = 600_000   # OWASP 2023 guidance for PBKDF2-HMAC-SHA256
COOKIE = "studio_session"
SESSION_SECONDS = 12 * 3600
OPEN_PATHS = {"/healthz", "/login", "/api/login", "/api/logout", "/favicon.ico"}


def make_hash(password: str, iterations: int = ITERATIONS) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
    return f"pbkdf2_sha256${iterations}${salt.hex()}${digest.hex()}"


def check(password: str, stored: str) -> bool:
    try:
        algo, iterations, salt, digest = stored.split("$")
        if algo != "pbkdf2_sha256":
            return False
        got = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), int(iterations))
        return hmac.compare_digest(got.hex(), digest)
    except (ValueError, TypeError):
        return False


def _session_key(stored_hash: str) -> bytes:
    return hmac.new(stored_hash.encode(), b"studio-session-v1", hashlib.sha256).digest()


def make_session(stored_hash: str, now: float | None = None) -> str:
    exp = int((now or time.time()) + SESSION_SECONDS)
    sig = hmac.new(_session_key(stored_hash), str(exp).encode(), hashlib.sha256).hexdigest()
    return f"{exp}.{sig}"


def session_ok(token: str | None, stored_hash: str, now: float | None = None) -> bool:
    if not token or "." not in token:
        return False
    exp, _, sig = token.partition(".")
    if not exp.isdigit() or int(exp) < (now or time.time()):
        return False
    want = hmac.new(_session_key(stored_hash), exp.encode(), hashlib.sha256).hexdigest()
    return hmac.compare_digest(sig, want)


def _basic(header: str | None) -> tuple[str, str] | None:
    if not header or not header.lower().startswith("basic "):
        return None
    try:
        user, _, password = base64.b64decode(header[6:].strip()).decode("utf-8").partition(":")
    except (binascii.Error, UnicodeDecodeError):
        return None
    return user, password


def _safe_next(value: str | None) -> str:
    return value if value and value.startswith("/") and not value.startswith("//") else "/"


def login_page(error: str = "", next_path: str = "/") -> str:
    err = f'<p class="err" role="alert">{html.escape(error)}</p>' if error else ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Sign in · Shorts Studio</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;min-height:100vh;display:flex;flex-direction:column;
font-family:Inter,system-ui,-apple-system,"Segoe UI",sans-serif;background:#f4f6fa;color:#0f1b33}}
header{{background:#0f1b33;color:#fff;padding:14px 24px;display:flex;align-items:center;gap:10px;font-weight:700}}
.logo{{width:30px;height:30px;border-radius:8px;background:#f5a35c;display:grid;place-items:center;color:#0f1b33}}
main{{flex:1;display:grid;place-items:center;padding:24px}}
.card{{background:#fff;border:1px solid #e3e8f0;border-radius:16px;padding:32px;width:100%;max-width:380px;
box-shadow:0 8px 30px rgba(15,27,51,.08)}}
h1{{font-size:22px;margin:0 0 6px}}p.sub{{margin:0 0 22px;color:#5b6678;font-size:14px}}
label{{display:block;font-size:14px;font-weight:600;margin-bottom:6px}}
input{{width:100%;padding:12px 14px;border:1px solid #cfd6e2;border-radius:10px;font-size:15px}}
input:focus{{outline:2px solid #0f1b33;border-color:#0f1b33}}
button{{margin-top:16px;width:100%;padding:12px;border:0;border-radius:10px;background:#0f1b33;color:#fff;
font-size:15px;font-weight:600;cursor:pointer}}button:hover{{background:#1d2d50}}
.err{{background:#fdecec;color:#a11d1d;border-radius:10px;padding:10px 12px;font-size:14px;margin:0 0 16px}}
.foot{{margin-top:18px;font-size:12px;color:#8a93a3;text-align:center}}
</style></head><body>
<header><span class="logo">▶</span>Shorts Studio</header>
<main><form class="card" method="post" action="/api/login">
<h1>Sign in</h1><p class="sub">Enter the studio password to continue.</p>{err}
<input type="hidden" name="next" value="{html.escape(next_path)}">
<label for="password">Password</label>
<input id="password" name="password" type="password" autocomplete="current-password" required autofocus>
<button type="submit">Sign in</button>
<p class="foot">Nothing is published without your approval.</p>
</form></main></body></html>"""


class PasswordLogin(BaseHTTPMiddleware):
    """Login page + signed cookie session; every path except OPEN_PATHS needs it."""

    def __init__(self, app, user: str, stored_hash: str):
        super().__init__(app)
        self.user, self.stored_hash = user, stored_hash
        self._basic_ok: set[str] = set()   # Basic headers already checked (PBKDF2 is slow on purpose)

    def _set_cookie(self, response: Response) -> Response:
        response.set_cookie(COOKIE, make_session(self.stored_hash), max_age=SESSION_SECONDS, httponly=True,
                            secure=True, samesite="lax", path="/")
        return response

    async def _login(self, request: Request) -> Response:
        body = (await request.body()).decode("utf-8", errors="replace")
        is_json = request.headers.get("content-type", "").startswith("application/json")
        if is_json:
            import json
            try:
                data = json.loads(body or "{}")
            except ValueError:
                data = {}
            password, next_path = str(data.get("password", "")), _safe_next(data.get("next"))
        else:
            form = parse_qs(body)
            password, next_path = (form.get("password") or [""])[0], _safe_next((form.get("next") or ["/"])[0])
        if password and check(password, self.stored_hash):
            ok = JSONResponse({"ok": True}) if is_json else RedirectResponse(next_path, status_code=303)
            return self._set_cookie(ok)
        await asyncio.sleep(1.0)   # slow down guessing (API Gateway throttles too)
        if is_json:
            return JSONResponse({"detail": "wrong password"}, status_code=401)
        return HTMLResponse(login_page("Wrong password. Try again.", next_path), status_code=401)

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path == "/login" and request.method == "GET":
            if session_ok(request.cookies.get(COOKIE), self.stored_hash):
                return RedirectResponse("/", status_code=303)
            return HTMLResponse(login_page(next_path=_safe_next(request.query_params.get("next"))),
                                headers={"Cache-Control": "no-store"})
        if path == "/api/login" and request.method == "POST":
            return await self._login(request)
        if path == "/api/logout":
            out = RedirectResponse("/login", status_code=303)
            out.delete_cookie(COOKIE, path="/")
            return out
        if path in OPEN_PATHS or session_ok(request.cookies.get(COOKIE), self.stored_hash):
            return await call_next(request)
        header = request.headers.get("authorization")
        if header in self._basic_ok:
            return await call_next(request)
        creds = _basic(header)
        if creds and hmac.compare_digest(creds[0], self.user) and check(creds[1], self.stored_hash):
            if len(self._basic_ok) < 50:
                self._basic_ok.add(header)
            return await call_next(request)
        if path.startswith("/api/"):
            return JSONResponse({"detail": "login required"}, status_code=401, headers={"X-Login-Required": "1"})
        return RedirectResponse(f"/login?next={quote(path)}", status_code=303)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python -I -m app.auth <file with the password>")
    print(make_hash(Path(sys.argv[1]).read_text(encoding="utf-8").strip()))
