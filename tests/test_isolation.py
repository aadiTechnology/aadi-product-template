"""The second-product proof: two companies in one database, one feature, no hand-written tenant filter anywhere, and the guard and the database policy as backstops."""
import os

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker

from aadi_org import tenancy
from aadi_platform.oidc import RelyingParty
from aadi_platform.tokens import TokenVerifier
from app import schema
from app.main import create_app
from app.models import Base, Note
from tests.test_template import ISSUER, SECRET, jwks, settings, sign_in, tok


def client(db_url, tid, email, sub):
    nonce = {}

    def token_endpoint(req):
        base = {"sub": sub, "email": email, "name": email.split("@")[0], "tid": tid, "tenant_slug": tid, "sid": "s", "ep": 0}
        return httpx.Response(200, json={"id_token": tok({**base, "aud": "demo-web", "nonce": nonce["n"]}), "access_token": tok({**base, "aud": "demo"})})

    s = settings(database_url=db_url)
    rp = RelyingParty(ISSUER, "demo-web", "http://app.test/auth/callback", SECRET, "demo", http=httpx.Client(transport=httpx.MockTransport(token_endpoint)),
                      verifier=TokenVerifier(ISSUER, "demo-web", fetch=lambda url: jwks()))
    c = TestClient(create_app(s, None, rp, web_dir=None), follow_redirects=False)
    assert sign_in(c, nonce).headers["location"] == "/"
    return c


@pytest.fixture()
def two(tmp_path):
    url = f"sqlite:///{tmp_path / 'p.db'}"
    ann = client(url, "A", "ann@a.test", "u1")  # first person of company A: administrator
    zed = client(url, "B", "zed@b.test", "u9")  # first person of company B: administrator
    assert ann.post("/api/org/users", json={"email": "bob@a.test", "name": "Bob"}).status_code in (200, 201)  # an administrator adds Bob, as a member
    return ann, zed, client(url, "A", "bob@a.test", "u2"), url


def test_a_company_never_sees_or_touches_anothers_notes(two):
    ann, zed, _, _ = two
    nid = ann.post("/api/notes", json={"body": "A's secret"}).json()["id"]
    assert [n["body"] for n in ann.get("/api/notes").json()["notes"]] == ["A's secret"]
    assert zed.get("/api/notes").json()["notes"] == []
    assert zed.delete(f"/api/notes/{nid}").status_code == 404  # not found, not forbidden: B cannot even learn it exists
    assert len(ann.get("/api/notes").json()["notes"]) == 1


def test_only_the_author_or_an_administrator_deletes(two):
    ann, _, bob, _ = two
    nid = bob.post("/api/notes", json={"body": "bob's"}).json()["id"]
    assert ann.delete(f"/api/notes/{nid}").status_code == 204  # Ann is an administrator
    nid2 = ann.post("/api/notes", json={"body": "ann's"}).json()["id"]
    assert bob.delete(f"/api/notes/{nid2}").status_code == 403


def test_the_company_look_is_per_company_and_checked(two):
    ann, zed, bob, _ = two
    assert ann.put("/api/ui-config", json={"config": {"theme": {"primaryColor": "#7b1fa2"}}}).status_code == 200
    assert zed.get("/api/ui-config").json()["config"] == {}
    assert bob.get("/api/ui-config").json()["config"]["theme"]["primaryColor"] == "#7b1fa2" and bob.get("/api/ui-config").json()["can_edit"] is False
    assert bob.put("/api/ui-config", json={"config": {}}).status_code == 403
    assert ann.put("/api/ui-config", json={"config": {"branding": {"logoUrl": "javascript:x"}}}).status_code == 422


def test_forgetting_the_company_fails_loudly_instead_of_leaking(two):
    *_, url = two
    S = sessionmaker(create_engine(url))
    with S() as db, pytest.raises(tenancy.TenantNotSet):
        db.scalars(select(Note)).all()


# ---- PostgreSQL: the database itself refuses cross-company access (runs only when a test server is reachable) ----
PG = os.environ.get("AADI_TEST_PG", "postgresql+psycopg://postgres:postgres@127.0.0.1:15442/postgres")


def test_row_level_security_on_a_real_database():
    try:
        admin = create_engine(PG, isolation_level="AUTOCOMMIT", connect_args={"connect_timeout": 3})
        with admin.connect() as c:
            c.execute(text("DROP DATABASE IF EXISTS sample_product_test"))
            c.execute(text("CREATE DATABASE sample_product_test"))
    except Exception:
        pytest.skip("no PostgreSQL test server")
    owner_url = PG.rsplit("/", 1)[0] + "/sample_product_test"
    owner = create_engine(owner_url)
    schema.migrate(owner_url)  # the same Alembic revisions production runs
    with owner.begin() as c:
        c.execute(text("DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname='sample_app') THEN CREATE ROLE sample_app LOGIN PASSWORD 'app'; END IF; END $$"))
        c.execute(text("GRANT USAGE ON SCHEMA public TO sample_app"))
        c.execute(text("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO sample_app"))
    S = sessionmaker(create_engine(owner_url.replace("postgres:postgres", "sample_app:app")), expire_on_commit=False)
    with S() as db:
        tenancy.scope(db, "A")
        db.add(Note(author="a", body="a-note"))
        db.commit()
    with S() as db:
        tenancy.scope(db, "B")
        db.add(Note(author="z", body="b-note"))
        db.commit()
    with S() as db:
        tenancy.scope(db, "A")
        assert [r[0] for r in db.execute(text("SELECT body FROM notes"))] == ["a-note"]  # raw SQL, no ORM filter: the policy still limits it
        with pytest.raises(Exception):
            db.execute(text("INSERT INTO notes (id, tenant_id, author, body, created_at) VALUES ('x','B','a','sneaky', now())"))
    with S() as db:
        assert db.execute(text("SELECT count(*) FROM notes")).scalar() == 0  # no company set: nothing
