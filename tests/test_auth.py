"""Shared-password login for the serverless studio (ADR-0033): login page, cookie session, Basic for scripts."""
import base64

from fastapi.testclient import TestClient

from app import auth
from app.api.main import create_app
from app.config import Settings

HASH = auth.make_hash("s3cret-pass", iterations=1000)


def basic(user: str, password: str) -> dict:
    return {"Authorization": "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()}


def make_client(tmp_path, hash_value=HASH):
    s = Settings(studio_root=tmp_path, database_url=f"sqlite:///{(tmp_path / 't.db').as_posix()}",
                 basic_auth_hash=hash_value)
    return TestClient(create_app(s), base_url="https://testserver")   # the cookie is Secure


def test_hash_round_trip_and_wrong_password():
    assert HASH.startswith("pbkdf2_sha256$1000$") and "s3cret" not in HASH
    assert auth.check("s3cret-pass", HASH) and not auth.check("nope", HASH)
    assert not auth.check("x", "garbage") and not auth.check("x", "md5$1$aa$bb")


def test_session_token_expires_and_is_tied_to_the_password():
    tok = auth.make_session(HASH, now=1000)
    assert auth.session_ok(tok, HASH, now=1001)
    assert not auth.session_ok(tok, HASH, now=1000 + auth.SESSION_SECONDS + 1)   # expired
    assert not auth.session_ok(tok, auth.make_hash("other", iterations=1000), now=1001)   # password changed
    assert not auth.session_ok("123.bad", HASH) and not auth.session_ok(None, HASH)


def test_pages_redirect_to_login_and_api_says_401(tmp_path):
    c = make_client(tmp_path)
    assert c.get("/healthz").status_code == 200
    r = c.get("/styles", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/login")
    r = c.get("/api/workspaces")
    assert r.status_code == 401 and r.headers["x-login-required"] == "1"
    page = c.get("/login")
    assert page.status_code == 200 and 'type="password"' in page.text and "Sign in" in page.text


def test_form_login_sets_cookie_then_everything_opens(tmp_path):
    c = make_client(tmp_path)
    bad = c.post("/api/login", data={"password": "wrong", "next": "/"}, follow_redirects=False)
    assert bad.status_code == 401 and "Wrong password" in bad.text and auth.COOKIE not in bad.cookies
    ok = c.post("/api/login", data={"password": "s3cret-pass", "next": "//evil.example"}, follow_redirects=False)
    assert ok.status_code == 303 and ok.headers["location"] == "/"          # no open redirect
    cookie = ok.headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=lax" in cookie
    assert c.get("/api/workspaces").status_code == 200                      # the session cookie is sent back
    assert c.get("/login", follow_redirects=False).headers["location"] == "/"
    assert c.get("/api/logout", follow_redirects=False).status_code == 303
    c.cookies.clear()
    assert c.get("/api/workspaces").status_code == 401


def test_json_login_and_basic_for_scripts(tmp_path):
    c = make_client(tmp_path)
    assert c.post("/api/login", json={"password": "wrong"}).status_code == 401
    assert c.post("/api/login", json={"password": "s3cret-pass"}).json() == {"ok": True}
    s = make_client(tmp_path)
    assert s.get("/api/workspaces", headers=basic("admin", "s3cret-pass")).status_code == 200
    assert s.get("/api/workspaces", headers=basic("someone", "s3cret-pass")).status_code == 401


def test_no_hash_means_no_login_like_the_caddy_server(tmp_path):
    assert make_client(tmp_path, None).get("/api/workspaces").status_code == 200
