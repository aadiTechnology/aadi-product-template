"""Who the product knows (people and roles from the organization kit), the company's open or closed state, and Identity events: all in the database.

Rules every product keeps, and the tests prove:
 * a person Identity vouches for is refused until THIS product has a record for them: an administrator added them by email, or they are the first person of
   a company (the administrator);
 * events only RESTRICT (suspend, close) or restore what an explicit event says; a suspended person is refused on their next request;
 * an event id is applied once.
Each method opens its own session and says which company it works in: ``scope`` for one company, ``unscoped`` only where an event or a sign-in must look across
companies."""
from __future__ import annotations

from aadi_org import tenancy
from aadi_org.service import OrgError, OrgService
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .models import ClosedCompany, ProcessedEvent
from .org import CATALOG, M


class Store:
    def __init__(self, session_factory):
        self.Session = session_factory

    def _person(self, svc: OrgService, m) -> dict:
        role = svc.db.get(M.Role, m.role_id)
        return {"email": m.email, "name": m.name, "role": role.key if role else "", "status": m.status, "caps": list(role.caps or []) if role else []}

    def link(self, sub: str, tid: str, email: str, name: str) -> dict | None:
        """At sign-in. None when the product has no record for this person."""
        with self.Session() as db:
            tenancy.scope(db, tid)
            svc = OrgService(db, M, CATALOG)
            try:
                m = svc.resolve(tid, sub, email, name, sub)
            except OrgError:
                db.commit()
                return None
            db.commit()
            return self._person(svc, m) if m is not None else None

    def person(self, sub: str, tid: str) -> dict | None:
        with self.Session() as db:
            tenancy.scope(db, tid)
            svc = OrgService(db, M, CATALOG)
            m = svc.member_for(tid, sub)
            return self._person(svc, m) if m is not None else None

    def company_open(self, tid: str) -> bool:
        with self.Session() as db:
            tenancy.scope(db, tid)
            return db.get(ClosedCompany, tid) is None

    def seen_event(self, event_id: str) -> bool:
        with self.Session() as db, tenancy.unscoped(db):
            db.add(ProcessedEvent(id=event_id))
            try:
                db.commit()
            except IntegrityError:
                return True
            return False

    def _set_status(self, ev: dict, frm: str, to: str) -> str:
        user = (ev.get("user") or {}).get("id")
        tenant = (ev.get("tenant") or {}).get("id")
        if not user:
            return "no change"
        with self.Session() as db, tenancy.unscoped(db):
            stmt = select(M.Member).where(M.Member.user_id == str(user), M.Member.status == frm)
            if tenant:
                stmt = stmt.where(M.Member.tenant_id == tenant)
            rows = db.scalars(stmt).all()
            for m in rows:
                m.status = to
            db.commit()
            return "applied" if rows else "no change"

    def suspend_event(self, ev: dict) -> str:
        return self._set_status(ev, "active", "suspended")

    def restore_event(self, ev: dict) -> str:  # only what was suspended, only on an explicit reactivation
        return self._set_status(ev, "suspended", "active")

    def subscription_event(self, ev: dict) -> str:
        tid = (ev.get("tenant") or {}).get("id")
        status = (ev.get("subscription") or {}).get("status") or (ev.get("tenant") or {}).get("status")
        if not tid or not status:
            return "no change"
        with self.Session() as db, tenancy.unscoped(db):
            row = db.get(ClosedCompany, tid)
            if status in ("active", "trial") and row is not None:
                db.delete(row)
                db.commit()
                return "applied"
            if status not in ("active", "trial") and row is None:
                db.add(ClosedCompany(tenant_id=tid))
                db.commit()
                return "applied"
            return "no change"
