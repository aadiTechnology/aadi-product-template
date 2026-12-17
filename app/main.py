"""Aadi product template: sign-in through Aadi Identity, a session, a membership check on every request, Identity change events, entitlements and the
Service Standard's error envelope, correlation id and JSON logs: everything a new Aadi product needs before its own business features.

Replace app/store.py with your database (people, roles) and add your own routes. Do NOT add a password form, a user table of passwords, or a role created
from a token: Identity is the only sign-in (Aadi_Service_Standard_v1.md section 2), and a person Identity vouches for is still refused until THIS product has
a record for them. Native pattern: use Identity's person id (sub) and company id (tid) directly as your keys (ADR-004).
"""
import html
import logging
import time
from dataclasses import dataclass
from pathlib import Path

import jwt
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from aadi_org import tenancy
from aadi_org.caps import Access
from aadi_org.router import Principal, create_org_router
from aadi_org.uiconfig import UI_CAPABILITY, create_ui_config_router
from aadi_platform import events, standard
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from aadi_platform.identity_client import IdentityClient
from aadi_platform.oidc import RelyingParty, SignInError

from . import schema
from .config import Settings
from .models import Base, TenantUiConfig
from .notes import create_notes_router
from .org import CATALOG, M
from .store import Store

log = logging.getLogger("template")
SESSION_COOKIE, TX_COOKIE = "session", "sso_tx"


def create_app(settings: Settings | None = None, store: Store | None = None, rp: RelyingParty | None = None, identity: IdentityClient | None = None, web_dir: Path | None | str = "auto") -> FastAPI:
    s = settings or Settings.from_env()
    rp = rp or RelyingParty(s.issuer, s.client_id, f"{s.base_url}/auth/callback", s.session_secret, s.product_key, client_secret=s.client_secret)
    identity = identity or IdentityClient(s.issuer, s.service_client_id, s.service_client_secret, s.product_secret, correlation_id=standard.current_correlation_id)
    standard.setup_json_logging(s.product_key)
    engine = create_engine(s.database_url, **({"poolclass": StaticPool, "connect_args": {"check_same_thread": False}} if s.database_url.startswith("sqlite") else {"pool_pre_ping": True}))
    SessionLocal = sessionmaker(engine, expire_on_commit=False)
    tenancy.install_guard(Base)
    if s.database_url.startswith("sqlite"):
        schema.create_schema(engine)  # tests; a real database is created by python -m app.schema (and Alembic once tables change)
    store = store or Store(SessionLocal)
    app_state_store = store
    app = FastAPI(title=f"{s.product_key} (from the Aadi product template)", docs_url=None, redoc_url=None)
    app.state.store, app.state.session_factory = app_state_store, SessionLocal
    receiver = events.EventReceiver(s.webhook_secret, store.seen_event, {
        "membership.suspended": store.suspend_event, "membership.removed": store.suspend_event, "membership.reactivated": store.restore_event,
        "user.suspended": store.suspend_event, "user.reactivated": store.restore_event, "subscription.changed": store.subscription_event,
        "tenant.status_changed": store.subscription_event}) if s.webhook_secret else None
    secure = s.base_url.startswith("https")

    @app.middleware("http")
    async def correlation(request: Request, call_next):
        cid = standard.correlation_id_from(request.headers)
        standard.set_correlation_id(cid)
        resp = await call_next(request)
        resp.headers[standard.HEADER] = cid
        return resp

    def fail(status: int, code: str, message: str):
        return JSONResponse(standard.error_body(code, message), status)

    def session_of(request: Request) -> dict | None:
        try:
            return jwt.decode(request.cookies.get(SESSION_COOKIE, ""), s.session_secret, algorithms=["HS256"])
        except jwt.PyJWTError:
            return None

    def current_person(request: Request):
        """(session, person) or (None, reason). The membership is checked on EVERY request: that is what makes a suspension take effect at once."""
        sess = session_of(request)
        if not sess:
            return None, "not signed in"
        person = store.person(sess["sub"], sess["tid"])
        if person is None or person["status"] != "active" or not store.company_open(sess["tid"]):
            return None, "no active access"
        return (sess, person), ""

    @app.get("/health")
    def health():
        return {"status": "ok", "product": s.product_key}

    @app.get("/auth/login")
    def login(tenant: str = ""):
        url, tx = rp.begin(tenant)
        resp = RedirectResponse(url, 303)
        resp.set_cookie(TX_COOKIE, tx, max_age=600, httponly=True, secure=secure, samesite="lax", path="/auth")
        return resp

    @app.get("/auth/callback")
    def callback(request: Request, code: str = "", state: str = "", error: str = ""):
        def back(reason):
            r = RedirectResponse(f"/?sign_in_error={reason}", 303)
            r.delete_cookie(TX_COOKIE, path="/auth")
            return r
        try:
            who = rp.finish(code, state, request.cookies.get(TX_COOKIE, ""), error)
        except SignInError as e:
            log.warning("sign-in failed", extra={"reason": e.reason})
            return back(e.reason)
        person = store.link(who.sub, who.tenant_id, who.email, who.name)  # refuses (None) a person this product has no record for: never creates one
        if person is None or person["status"] != "active":
            log.warning("sign-in refused: no local record", extra={"tenant_id": who.tenant_id})
            return back("no_access")
        token = jwt.encode({"sub": who.sub, "tid": who.tenant_id, "slug": who.tenant_slug, "email": who.email, "name": who.name, "exp": int(time.time()) + s.session_minutes * 60},
                           s.session_secret, algorithm="HS256")
        resp = RedirectResponse("/", 303)
        resp.set_cookie(SESSION_COOKIE, token, max_age=s.session_minutes * 60, httponly=True, secure=secure, samesite="lax")
        resp.delete_cookie(TX_COOKIE, path="/auth")
        return resp

    @app.get("/auth/logout")
    def logout():
        resp = RedirectResponse(rp.logout_url(f"{s.base_url}/"), 303)
        resp.delete_cookie(SESSION_COOKIE)
        return resp

    @app.get("/api/me")
    def me(request: Request):
        got, why = current_person(request)
        if got is None:
            return fail(401 if why == "not signed in" else 403, "unauthenticated" if why == "not signed in" else "forbidden", why)
        sess, person = got
        return {"person": sess["sub"], "email": sess["email"], "name": sess["name"], "company": sess["tid"], "company_slug": sess["slug"], "role": person["role"], "caps": person["caps"],
                "entitlement": identity.entitlements(sess["tid"]) if identity.enabled else None}

    @app.post("/identity/events")
    async def identity_events(request: Request):
        if receiver is None:
            return fail(404, "not_found", "events are not configured")
        raw = (await request.body()).decode()
        try:
            return receiver.handle(raw, request.headers.get(events.HEADER))
        except events.EventError as e:
            return fail(e.status, "bad_event", str(e))

    # ---- who is signed in, what they may do, and tenant isolation (all from the kits)
    @dataclass
    class Who:
        tenant_id: str
        user_id: str
        email: str
        role: str
        access: Access

        def can(self, cap: str) -> bool:
            return self.access.has(cap)

    def principal(request: Request) -> Principal:
        """Who is signed in (the session), before any account check. A company whose subscription is not active is refused here, for every route."""
        sess = session_of(request)
        if not sess:
            raise HTTPException(401, "not signed in")
        if not store.company_open(sess["tid"]):
            raise HTTPException(403, "no active access")
        return Principal(user_id=sess["sub"], tenant_id=sess["tid"], email=sess.get("email", ""), name=sess.get("name", ""), identity_id=sess["sub"])

    def user(request: Request, p: Principal = Depends(principal)) -> Who:
        person = store.person(p.user_id, p.tenant_id)  # checked on EVERY request: a suspension takes effect at once
        if person is None or person["status"] != "active":
            raise HTTPException(403, "no active access")
        return Who(p.tenant_id, p.user_id, p.email, person["role"], Access(person["caps"]))

    def manager(u: Who = Depends(user)) -> Who:
        if not u.can(UI_CAPABILITY.key):
            raise HTTPException(403, "Only an administrator can change the company look.")
        return u

    def get_db(p: Principal = Depends(principal)):
        with SessionLocal() as db:
            tenancy.scope(db, p.tenant_id)  # from here every query is limited to the signed-in company
            yield db

    app.include_router(create_ui_config_router(get_db=get_db, user=user, manager=manager, Model=TenantUiConfig), prefix="/api")
    app.include_router(create_notes_router(get_db, user), prefix="/api")
    app.include_router(create_org_router(get_db=get_db, principal=principal, M=M, catalog=CATALOG), prefix="/api")  # people, departments, roles, activity: /api/org/*

    @app.exception_handler(HTTPException)
    async def http_error(_, exc: HTTPException):
        code = {401: "unauthenticated", 403: "forbidden", 404: "not_found", 422: "invalid"}.get(exc.status_code, "error")
        return fail(exc.status_code, code, str(exc.detail))

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request, sign_in_error: str = ""):
        got, why = current_person(request)
        if got is None:
            msg = {"no_access": "Aadi Identity signed you in, but this product has no access for you yet. Ask your administrator.", "expired": "The sign-in took too long. Try again.",
                   "denied": "Sign-in was cancelled."}.get(sign_in_error, "" if not sign_in_error else "Sign-in failed. Try again.")
            return f"<!doctype html><meta charset=utf-8><title>{html.escape(s.product_key)}</title><h1>{html.escape(s.product_key)}</h1><p>{html.escape(msg)}</p><p><a id=signin href=/auth/login>Sign in with Aadi</a></p>"
        sess, person = got
        ent = identity.entitlements(sess["tid"]) if identity.enabled else None
        feats = ", ".join(ent["features"]) if ent and ent["features"] else "none"
        return (f"<!doctype html><meta charset=utf-8><title>{html.escape(s.product_key)}</title><h1>{html.escape(s.product_key)}</h1>"
                f"<p id=who>Signed in as <b>{html.escape(sess['name'])}</b> ({html.escape(sess['email'])}) in company <b>{html.escape(sess['slug'])}</b>, role {html.escape(person['role'])}.</p>"
                f"<p id=plan>Plan features: {html.escape(feats)}</p><p><a id=signout href=/auth/logout>Sign out</a></p>")

    dist = Path(__file__).resolve().parents[1] / "frontend" / "dist" if web_dir == "auto" else web_dir
    if dist is not None and Path(dist).is_dir():  # the built web app (Aadi UI kit): served for every address the API does not own, so the page works after a reload on any screen
        app.router.routes = [r for r in app.router.routes if getattr(r, "path", None) != "/"]
        app.mount("/", StaticFiles(directory=dist, html=True), name="web")
    return app


app = None  # created by `uvicorn app.main:factory --factory` so importing this module needs no environment


def factory() -> FastAPI:
    return create_app()
