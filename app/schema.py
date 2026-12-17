"""Building and changing the database. Real databases: Alembic revisions in alembic/versions (``migrate``), run as the owner login on every start by ``python -m app.schema``,
which then grants the product's own login its rights. Tests on SQLite build the tables straight from the models (``create_schema``)."""
from pathlib import Path

from aadi_org import tenancy

from .models import Base


ROOT = Path(__file__).resolve().parents[1]


def migrate(url: str) -> None:
    """Bring the database to the latest revision (alembic/versions). This is how a real database is built and changed."""
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    command.upgrade(cfg, "head")


def create_schema(engine) -> None:
    """Tests on SQLite only: builds the tables straight from the models. A real database uses migrate()."""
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


if __name__ == "__main__":  # python -m app.schema: runs the migrations with the OWNER login in DATABASE_ADMIN_URL; the product itself runs with DATABASE_URL
    import os

    from sqlalchemy import create_engine
    from sqlalchemy.engine import make_url

    admin_url = os.environ.get("DATABASE_ADMIN_URL") or os.environ["DATABASE_URL"]
    migrate(admin_url)
    admin = create_engine(admin_url)
    app_login = make_url(os.environ["DATABASE_URL"]).username
    if app_login and app_login != admin.url.username:
        grant_to_app_login(admin, app_login)
    print("schema ready")
