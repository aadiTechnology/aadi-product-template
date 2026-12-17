"""The template's own tests: sign-in, refusal of unknown people, membership checked on every request, events, config, kit integrity. They use a pretend Identity."""
import json
import time
import urllib.parse
from pathlib import Path

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from aadi_platform import events, vendoring
from aadi_platform.oidc import RelyingParty
from aadi_platform.tokens import TokenVerifier
from app.config import Settings
from app.main import create_app
from app.store import Store

ROOT = Path(__file__).resolve().parents[1]
ISSUER = "https://id.test"
SECRET = "s" * 40
HOOK = "webhook-secret"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def jwks():
    j = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key()))
    j.update(kid="k1", use="sig", alg="RS256")
    return {"keys": [j]}


def tok(claims):
    now = int(time.time())
    return jwt.encode({"iss": ISSUER, "iat": now, "exp": now + 300, **claims}, KEY, algorithm="RS256", headers={"kid": "k1"})


def settings(**over):
    base = dict(product_key="demo", issuer=ISSUER, client_id="demo-web", client_secret="", base_url="http://app.test", session_secret=SECRET, webhook_secret=HOOK,
                allowed_emails=("ann@example.com", "bob@example.com"), admin_emails=("ann@example.com",))
    return Settings(**{**base, **over})


def build(person=("u1", "Ann@Example.com", "Ann")):
    sub, email, name = person
    nonce = {}

    def token_endpoint(req):
        base = {"sub": sub, "email": email, "name": name, "tid": "t1", "tenant_slug": "acme", "sid": "s1", "ep": 0}
        return httpx.Response(200, json={"id_token": tok({**base, "aud": "demo-web", "nonce": nonce["n"]}), "access_token": tok({**base, "aud": "demo"})})

    s = settings()
    rp = RelyingParty(ISSUER, "demo-web", "http://app.test/auth/callback", SECRET, "demo", http=httpx.Client(transport=httpx.MockTransport(token_endpoint)),
                      verifier=TokenVerifier(ISSUER, "demo-web", fetch=lambda url: jwks()))
    store = Store(s.allowed_emails, s.admin_emails)
    return TestClient(create_app(s, store, rp, web_dir=None), follow_redirects=False), store, nonce


def sign_in(c, nonce):
    r = c.get("/auth/login")
    assert r.status_code == 303 and r.headers["location"].startswith(f"{ISSUER}/authorize?")
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(r.headers["location"]).query))
    nonce["n"] = q["nonce"]
    return c.get("/auth/callback", params={"code": "c", "state": q["state"]})


def event(c, kind, user="u1", tenant="t1", eid="e1", status=None, sign=True):
    body = {"id": eid, "type": kind, "at": "now", "user": {"id": user}, "tenant": {"id": tenant, **({"status": status} if status else {})}}
    if status and kind == "subscription.changed":
        body["subscription"] = {"product": "demo", "status": status}
    raw = json.dumps(body, separators=(",", ":"))
    return c.post("/identity/events", content=raw, headers={events.HEADER: events.signature_header(HOOK, raw) if sign else "t=1,v1=bad"})


# ---- basics ----
def test_health_correlation_id_and_error_envelope():
    c, _, _ = build()
    assert c.get("/health").json() == {"status": "ok", "product": "demo"}
    r = c.get("/api/me", headers={"X-Correlation-Id": "abc-1"})
    assert r.status_code == 401 and r.headers["x-correlation-id"] == "abc-1"
    assert r.json() == {"error": {"code": "unauthenticated", "message": "not signed in", "details": []}, "correlation_id": "abc-1"}


def test_the_home_page_offers_sign_in_when_signed_out():
    c, _, _ = build()
    assert 'href=/auth/login' in c.get("/").text


# ---- sign-in ----
def test_full_sign_in_gives_a_session_and_the_person_page():
    c, store, nonce = build()
    r = sign_in(c, nonce)
    assert r.status_code == 303 and r.headers["location"] == "/"
    assert "session=" in r.headers["set-cookie"] and "HttpOnly" in r.headers["set-cookie"]
    me = c.get("/api/me").json()
    assert (me["email"], me["name"], me["company_slug"], me["role"]) == ("ann@example.com", "Ann", "acme", "admin")
    page = c.get("/").text
    assert "Signed in as <b>Ann</b>" in page and "company <b>acme</b>" in page


def test_a_person_identity_vouches_for_but_this_product_does_not_know_is_refused():
    c, store, nonce = build(person=("u9", "stranger@example.com", "Stranger"))
    r = sign_in(c, nonce)
    assert r.status_code == 303 and r.headers["location"] == "/?sign_in_error=no_access"
    assert c.get("/api/me").status_code == 401 and not store.people  # no session, and no person was created from the token


def test_forged_or_stale_callbacks_are_refused():
    c, _, nonce = build()
    r = c.get("/auth/login")
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(r.headers["location"]).query))
    nonce["n"] = q["nonce"]
    assert c.get("/auth/callback", params={"code": "c", "state": "forged"}).headers["location"] == "/?sign_in_error=state"
    assert c.get("/auth/callback", params={"error": "access_denied"}).headers["location"] == "/?sign_in_error=denied"
    fresh, _, _ = build()  # a browser that never started a sign-in
    assert fresh.get("/auth/callback", params={"code": "c", "state": q["state"]}).headers["location"] == "/?sign_in_error=expired"
    assert c.get("/api/me").status_code == 401


def test_a_tampered_session_cookie_is_not_a_session():
    c, _, nonce = build()
    sign_in(c, nonce)
    c.cookies.set("session", jwt.encode({"sub": "u1", "tid": "t1", "slug": "x", "email": "a@b.c", "name": "n", "exp": int(time.time()) + 99}, "wrong-secret" * 4, algorithm="HS256"))
    assert c.get("/api/me").status_code == 401


# ---- membership is checked on every request; events ----
def test_a_suspension_event_takes_effect_on_the_next_request():
    c, store, nonce = build()
    sign_in(c, nonce)
    assert c.get("/api/me").status_code == 200
    r = event(c, "membership.suspended")
    assert r.status_code == 200 and r.json() == {"event": "e1", "result": "applied"}
    assert c.get("/api/me").status_code == 403  # the same valid session, refused at once
    assert event(c, "membership.suspended").json()["result"] == "duplicate"  # repeats are harmless
    assert event(c, "membership.suspended", eid="e2").json()["result"] == "no change"
    event(c, "membership.reactivated", eid="e3")
    assert c.get("/api/me").status_code == 200  # restored only by an explicit reactivation


def test_a_closed_company_is_refused_and_reopened():
    c, _, nonce = build()
    sign_in(c, nonce)
    event(c, "subscription.changed", eid="e1", status="cancelled")
    assert c.get("/api/me").status_code == 403
    event(c, "subscription.changed", eid="e2", status="active")
    assert c.get("/api/me").status_code == 200


def test_events_must_be_signed_and_well_formed():
    c, _, _ = build()
    assert event(c, "membership.suspended", sign=False).status_code == 401
    raw = "not json"
    r = c.post("/identity/events", content=raw, headers={events.HEADER: events.signature_header(HOOK, raw)})
    assert r.status_code == 400 and r.json()["error"]["code"] == "bad_event"
    stale = c.post("/identity/events", content=raw, headers={events.HEADER: events.signature_header(HOOK, raw, now=int(time.time()) - 900)})
    assert stale.status_code == 401


def test_events_are_off_without_a_secret():
    c = TestClient(create_app(settings(webhook_secret=""), Store(), None), follow_redirects=False)
    assert c.post("/identity/events", content="{}").status_code == 404


# ---- configuration and kit integrity ----
def test_unsafe_configuration_is_refused():
    good = {"IDENTITY_ISSUER": "https://id.example.com", "IDENTITY_CLIENT_ID": "x", "APP_BASE_URL": "https://app.example.com", "SESSION_SECRET": "s" * 32}
    assert Settings.from_env(good).product_key == "template-demo"
    for bad in ({**good, "SESSION_SECRET": "short"}, {**good, "IDENTITY_ISSUER": "http://id.example.com"}, {**good, "APP_BASE_URL": ""}, {}):
        with pytest.raises(RuntimeError):
            Settings.from_env(bad)
    assert Settings.from_env({**good, "IDENTITY_ISSUER": "http://localhost:8010", "APP_ENV": "development"}).issuer == "http://localhost:8010"


def test_the_vendored_kit_is_exactly_the_recorded_version():
    assert vendoring.verify(ROOT / "aadi_platform") == [], "the kit copy was edited: change the kit and run tools/vendor.py install again"


# ---- the company's look and feel ----
def test_only_an_administrator_changes_the_company_look_and_it_is_checked():
    c, store, nonce = build()
    sign_in(c, nonce)  # Ann is an administrator (ADMIN_EMAILS)
    assert c.get("/api/ui-config").json() == {"config": {}, "schema_version": 1, "can_edit": True}
    ok = c.put("/api/ui-config", json={"config": {"theme": {"primaryColor": "#7b1fa2"}, "branding": {"name": "Example School"}}})
    assert ok.status_code == 200 and c.get("/api/ui-config").json()["config"]["theme"]["primaryColor"] == "#7b1fa2"
    for bad in ({"branding": {"logoUrl": "javascript:alert(1)"}}, {"theme": {"primaryColor": "red"}}, {"custom_css": "x"}):
        assert c.put("/api/ui-config", json={"config": bad}).status_code == 422
    assert c.put("/api/ui-config", content=b"x" * 5000).status_code == 413
    assert c.delete("/api/ui-config").status_code == 204 and c.get("/api/ui-config").json()["config"] == {}


def test_a_member_sees_the_look_but_cannot_change_it_and_signed_out_sees_nothing():
    c, store, nonce = build(person=("u2", "bob@example.com", "Bob"))
    assert c.get("/api/ui-config").status_code == 401
    sign_in(c, nonce)
    store.ui_config["t1"] = {"theme": {"primaryColor": "#00897b"}}
    r = c.get("/api/ui-config").json()
    assert r["config"]["theme"]["primaryColor"] == "#00897b" and r["can_edit"] is False
    assert c.put("/api/ui-config", json={"config": {}}).status_code == 403
    assert c.delete("/api/ui-config").status_code == 403


def test_one_company_never_sees_anothers_look():
    c, store, nonce = build()
    sign_in(c, nonce)
    store.ui_config["other-company"] = {"theme": {"primaryColor": "#ff0000"}}
    assert c.get("/api/ui-config").json()["config"] == {}


def test_the_built_web_app_is_served_when_it_exists(tmp_path):
    (tmp_path / "index.html").write_text("<title>web app</title>", encoding="utf-8")
    s = settings()
    c = TestClient(create_app(s, Store(s.allowed_emails, s.admin_emails), web_dir=tmp_path), follow_redirects=False)
    assert "web app" in c.get("/").text and c.get("/health").json()["status"] == "ok" and c.get("/api/me").status_code == 401
