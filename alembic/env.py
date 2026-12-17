"""Alembic environment. Migrations run as the OWNER login (DATABASE_ADMIN_URL, else DATABASE_URL): the product's own login cannot create tables.

New tenant table? Create it in a revision, then call `tenancy.enable_rls(op.get_bind(), ["table_name"])` in the same revision. New capability? Call
`aadi_org.migration.grant_to_system_roles(op.get_bind(), {"admin": ["x.manage"]})` in the same revision. tests/test_migrations.py fails if either is forgotten."""
import os

from alembic import context
from sqlalchemy import create_engine

from app import org  # noqa: F401  (registers the organization kit's tables on Base)
from app.models import Base

target_metadata = Base.metadata


def _url() -> str:
    url = context.config.get_main_option("sqlalchemy.url") or os.environ.get("DATABASE_ADMIN_URL") or os.environ.get("DATABASE_URL", "")
    if not url:
        raise SystemExit("Set DATABASE_ADMIN_URL (or DATABASE_URL) before running migrations.")
    return url


with create_engine(_url()).connect() as connection:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()
