"""People and roles (aadi-org-kit) wired into the product: who may do what, and that an administrator's change takes effect on the person's next request."""
import os

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from aadi_org import tenancy
from app import schema
from app.org import M
from app.store import Store
from tests.test_isolation import client, two  # noqa: F401  (fixture)


def user_id(c, email):
    return next(u["id"] for u in c.get("/api/org/users").json() if u["email"] == email)


def test_a_member_has_the_member_role_and_only_what_it_grants(two):
    ann, _, bob, _ = two
    me = bob.get("/api/me").json()
    assert me["role"] == "member" and "notes.write" in me["caps"] and "settings.manage" not in me["caps"]
    assert bob.post("/api/notes", json={"body": "hello"}).status_code == 201
    assert bob.get("/api/org/users").status_code == 403  # people management is for administrators
    assert bob.put("/api/ui-config", json={"config": {}}).status_code == 403
    assert {u["email"] for u in ann.get("/api/org/users").json()} == {"ann@a.test", "bob@a.test"}


def test_an_administrator_takes_a_capability_away_and_it_bites_at_once(two):
    ann, _, bob, _ = two
    matrix = ann.get("/api/org/matrix").json()
    member = next(r for r in matrix["roles"] if r["key"] == "member")
    keep = [k if k != "notes.write" else None for k in member["grants"]]
    assert ann.put(f"/api/org/roles/{member['id']}", json={"caps": [k for k in keep if k]}).status_code == 200
    assert bob.post("/api/notes", json={"body": "now refused"}).status_code == 403
    assert bob.get("/api/notes").status_code == 200  # reading is still allowed


def test_suspending_a_person_stops_them_on_their_next_request(two):
    ann, _, bob, _ = two
    assert bob.get("/api/me").status_code == 200
    assert ann.post(f"/api/org/users/{user_id(ann, 'bob@a.test')}/suspend").status_code == 200
    assert bob.get("/api/me").status_code == 403 and bob.get("/api/notes").status_code == 403
    assert ann.post(f"/api/org/users/{user_id(ann, 'bob@a.test')}/reactivate").status_code == 200
    assert bob.get("/api/me").status_code == 200


def test_the_activity_log_records_people_changes_for_the_company_only(two):
    ann, zed, _, _ = two
    ann.post(f"/api/org/users/{user_id(ann, 'bob@a.test')}/suspend")
    actions = [a["action"] for a in ann.get("/api/org/audit").json()["items"]]
    assert any(a.startswith("member.") for a in actions)
    assert not any("suspend" in a for a in [x["action"] for x in zed.get("/api/org/audit").json()["items"]])


# ---- PostgreSQL: sign-in and Identity events still work when the database enforces the company policy ----
PG = os.environ.get("AADI_TEST_PG", "postgresql+psycopg://postgres:postgres@127.0.0.1:15442/postgres")


def test_sign_in_and_events_work_under_row_level_security():
    try:
        admin = create_engine(PG, isolation_level="AUTOCOMMIT", connect_args={"connect_timeout": 3})
        with admin.connect() as c:
            c.execute(text("DROP DATABASE IF EXISTS sample_people_test"))
            c.execute(text("CREATE DATABASE sample_people_test"))
    except Exception:
        pytest.skip("no PostgreSQL test server")
    owner_url = PG.rsplit("/", 1)[0] + "/sample_people_test"
    owner = create_engine(owner_url)
    schema.migrate(owner_url)  # the same Alembic revisions production runs
    with owner.begin() as c:
        c.execute(text("DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='sample_app') THEN CREATE ROLE sample_app LOGIN PASSWORD 'app'; END IF; END $$"))
    schema.grant_to_app_login(owner, "sample_app")
    from aadi_org import tenancy as t
    t.install_guard(schema.Base)
    store = Store(sessionmaker(create_engine(owner_url.replace("postgres:postgres", "sample_app:app")), expire_on_commit=False))
    ann = store.link("u1", "A", "ann@a.test", "Ann")
    assert ann["role"] == "admin"
    assert store.link("u9", "A", "stranger@a.test", "S") is None  # not added by an administrator
    assert store.link("z1", "B", "zed@b.test", "Zed")["role"] == "admin"  # company B's own first person
    assert store.suspend_event({"user": {"id": "u1"}, "tenant": {"id": "A"}}) == "applied"
    assert store.person("u1", "A")["status"] == "suspended" and store.person("z1", "B")["status"] == "active"
    assert store.seen_event("e1") is False and store.seen_event("e1") is True
    assert store.subscription_event({"tenant": {"id": "B", "status": "cancelled"}}) == "applied" and store.company_open("B") is False and store.company_open("A") is True
