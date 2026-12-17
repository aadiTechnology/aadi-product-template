"""DEMO store (in memory). A real product replaces this with its database. The rules it shows are the ones every product must keep:
 * never create a person, a role or a company from a token: ``link`` returns None for someone this product has no record for;
 * events only RESTRICT (suspend) or restore what an explicit event says; a suspended person is refused on their next request;
 * an event id is applied once.
In a real product ``seen_event`` writes the id in the same transaction as the change."""
from __future__ import annotations


class Store:
    def __init__(self, allowed_emails: tuple[str, ...] = (), admin_emails: tuple[str, ...] = ()):
        self.allowed = {e.lower() for e in allowed_emails}
        self.admins = {e.lower() for e in admin_emails}
        self.ui_config: dict[str, dict] = {}  # company -> look and feel (a real product stores this with aadi_org.uiconfig)
        self.people: dict[tuple[str, str], dict] = {}  # (company, Identity person id) -> record
        self.closed_companies: set[str] = set()
        self.seen: set[str] = set()

    def link(self, sub: str, tid: str, email: str, name: str) -> dict | None:
        key = (tid, sub)
        if key not in self.people:
            if email.lower() not in self.allowed:  # the product has no record of this person: refuse
                return None
            self.people[key] = {"email": email.lower(), "name": name, "role": "admin" if email.lower() in self.admins else "member", "status": "active"}
        return self.people[key]

    def person(self, sub: str, tid: str) -> dict | None:
        return self.people.get((tid, sub))

    def company_open(self, tid: str) -> bool:
        return tid not in self.closed_companies

    def seen_event(self, event_id: str) -> bool:
        dup = event_id in self.seen
        self.seen.add(event_id)
        return dup

    def _people_of(self, ev: dict):
        user = (ev.get("user") or {}).get("id")
        tenant = (ev.get("tenant") or {}).get("id")
        return [(k, p) for k, p in self.people.items() if k[1] == user and (tenant is None or k[0] == tenant)]

    def suspend_event(self, ev: dict) -> str:
        changed = False
        for _, p in self._people_of(ev):
            if p["status"] == "active":
                p["status"], changed = "suspended", True
        return "applied" if changed else "no change"

    def restore_event(self, ev: dict) -> str:
        changed = False
        for _, p in self._people_of(ev):
            if p["status"] == "suspended":  # only what was suspended, only on an explicit reactivation
                p["status"], changed = "active", True
        return "applied" if changed else "no change"

    def subscription_event(self, ev: dict) -> str:
        tid = (ev.get("tenant") or {}).get("id")
        status = (ev.get("subscription") or {}).get("status") or (ev.get("tenant") or {}).get("status")
        if not tid or not status:
            return "no change"
        if status in ("active", "trial") and tid in self.closed_companies:
            self.closed_companies.discard(tid)
            return "applied"
        if status not in ("active", "trial") and tid not in self.closed_companies:
            self.closed_companies.add(tid)
            return "applied"
        return "no change"
