"""Create the tables and the database-level tenant policy. A real product uses Alembic revisions that call the same two lines (see aadi_org.migration / tenancy)."""
from aadi_org import tenancy

from .models import Base


def create_schema(engine) -> None:
    Base.metadata.create_all(engine)
    with engine.begin() as c:
        tenancy.enable_rls(c, tenancy.tenant_tables(Base))  # PostgreSQL only: a no-op elsewhere


def grant_to_app_login(engine, login: str) -> None:
    """The product runs as an ordinary login (never the owner or a superuser: both skip the row-level policy)."""
    if engine.dialect.name != "postgresql":
        return
    from sqlalchemy import text
    with engine.begin() as c:
        c.execute(text(f'GRANT USAGE ON SCHEMA public TO "{login}"'))
        c.execute(text(f'GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO "{login}"'))
        c.execute(text(f'GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO "{login}"'))  # the activity log's counter


if __name__ == "__main__":  # python -m app.schema: run with the OWNER login in DATABASE_ADMIN_URL; the product itself runs with DATABASE_URL
    import os

    from sqlalchemy import create_engine
    from sqlalchemy.engine import make_url

    admin = create_engine(os.environ.get("DATABASE_ADMIN_URL") or os.environ["DATABASE_URL"])
    create_schema(admin)
    app_login = make_url(os.environ["DATABASE_URL"]).username
    if app_login and app_login != admin.url.username:
        grant_to_app_login(admin, app_login)
    print("schema ready")
