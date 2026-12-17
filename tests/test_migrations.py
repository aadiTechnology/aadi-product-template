"""The migrations are the database. These tests fail when a model changes without a revision, or a company table is added without the row-level policy."""
import os

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from aadi_org import tenancy
from app import org  # noqa: F401
from app import schema
from app.models import Base

PG = os.environ.get("AADI_TEST_PG", "postgresql+psycopg://postgres:postgres@127.0.0.1:15442/postgres")
EXPECTED = set(Base.metadata.tables)


def test_migrations_build_every_table_on_sqlite_and_go_back(tmp_path):
    url = f"sqlite:///{tmp_path / 'm.db'}"
    schema.migrate(url)
    schema.migrate(url)  # running again is harmless
    assert set(inspect(create_engine(url)).get_table_names()) == EXPECTED | {"alembic_version"}
    from alembic import command
    from alembic.config import Config
    cfg = Config(str(schema.ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(schema.ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.downgrade(cfg, "base")
    assert set(inspect(create_engine(url)).get_table_names()) <= {"alembic_version"}


def test_the_company_tables_listed_in_the_first_revision_are_all_of_them():
    import importlib.util
    spec = importlib.util.spec_from_file_location("rev1", schema.ROOT / "alembic" / "versions" / "0001_initial.py")
    rev = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rev)
    assert sorted(rev.TENANT_TABLES) == tenancy.tenant_tables(Base), "a table with tenant_id needs the row-level policy: call tenancy.enable_rls in its revision"


@pytest.fixture()
def pg_url():
    try:
        admin = create_engine(PG, isolation_level="AUTOCOMMIT", connect_args={"connect_timeout": 3})
        with admin.connect() as c:
            c.execute(text("DROP DATABASE IF EXISTS sample_migrations_test"))
            c.execute(text("CREATE DATABASE sample_migrations_test"))
    except Exception:
        pytest.skip("no PostgreSQL test server")
    return PG.rsplit("/", 1)[0] + "/sample_migrations_test"


def test_on_postgresql_the_models_and_the_migrations_agree_and_every_company_table_has_the_policy(pg_url):
    schema.migrate(pg_url)
    eng = create_engine(pg_url)
    with eng.connect() as c:
        diff = compare_metadata(MigrationContext.configure(c), Base.metadata)
        assert diff == [], f"a model changed without a revision: {diff}"
        secured = {r[0] for r in c.execute(text("SELECT relname FROM pg_class WHERE relrowsecurity AND relforcerowsecurity"))}
    assert secured == set(tenancy.tenant_tables(Base))
