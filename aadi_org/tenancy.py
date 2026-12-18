"""Tenant isolation that does not depend on every query remembering a filter.

Two layers, both fail closed:

1. **Application guard** (any database): ``install_guard(Base)`` makes every SELECT, UPDATE and DELETE on a table with a ``tenant_id`` column add
   ``tenant_id = <this session's company>`` automatically, and refuses to save a row that belongs to another company. A session with no company set
   and not marked ``unscoped`` raises ``TenantNotSet`` instead of returning everyone's rows.
2. **Database policy** (PostgreSQL): ``enable_rls(bind, tables)`` adds row-level security, so even a query that bypasses the ORM sees only its own company.
   The guard sets ``app.tenant_id`` on each transaction. Run the product as an ordinary database login, not a superuser or the table owner (both skip the
   policy; ``enable_rls`` uses FORCE so the owner is covered too, but a superuser never is).

Use::

    install_guard(Base)                                   # once, at start-up
    def get_db(principal = Depends(principal)):           # per request
        with SessionLocal() as db:
            scope(db, principal.tenant_id); yield db
    with unscoped(db): ...                                # sign-in lookups, Identity events, scheduled jobs: say so explicitly
"""
from __future__ import annotations

from contextlib import contextmanager

from sqlalchemy import event, text
from sqlalchemy.orm import Session, with_loader_criteria
from sqlalchemy.sql import visitors
from sqlalchemy.sql.selectable import TableClause

KEY = "aadi_tenant"
UNSCOPED = "aadi_unscoped"
_INSTALLED: set[int] = set()


class TenantNotSet(RuntimeError):
    """A query on a company's data ran with no company chosen. Call scope(db, tenant_id), or unscoped(db) for work that is deliberately across companies."""


class TenantMismatch(RuntimeError):
    """A row was about to be saved for a company other than the session's."""


def scope(db: Session, tenant_id: str) -> Session:
    if not tenant_id:
        raise TenantNotSet("A company id is required.")
    db.info[KEY] = str(tenant_id)
    db.info.pop(UNSCOPED, None)
    return db


@contextmanager
def unscoped(db: Session):
    """Deliberately work across companies (look up who is signing in, apply an Identity event, run a scheduled job). Keep these blocks small and few."""
    before = (db.info.get(KEY), db.info.get(UNSCOPED))
    db.info.pop(KEY, None)
    db.info[UNSCOPED] = True
    try:
        yield db
    finally:
        db.info.pop(UNSCOPED, None)
        if before[0] is not None:
            db.info[KEY] = before[0]


def _tenant_classes(Base):
    return [m.class_ for m in Base.registry.mappers if "tenant_id" in m.columns]


def install_guard(Base) -> None:
    """Attach the guard to every session of ``Base`` (idempotent). Tables without a tenant_id column are untouched."""
    if id(Base) in _INSTALLED:
        return
    _INSTALLED.add(id(Base))

    @event.listens_for(Session, "do_orm_execute")
    def _filter(state):
        if not (state.is_select or state.is_update or state.is_delete):
            return
        db = state.session
        tid = db.info.get(KEY)
        if tid is None:
            if db.info.get(UNSCOPED) or not _reads_company_data(state, Base):
                return
            raise TenantNotSet("This query reads a company's data but no company is set on the session: use scope(db, tenant_id) or unscoped(db).")
        stmt = state.statement
        for cls in _tenant_classes(Base):
            stmt = stmt.options(with_loader_criteria(cls, cls.tenant_id == tid, include_aliases=True))
        state.statement = stmt

    @event.listens_for(Session, "before_flush")
    def _check(db, ctx, instances):
        tid = db.info.get(KEY)
        if tid is None:
            return
        for obj in list(db.new) + list(db.dirty):
            if isinstance(obj, tuple(_tenant_classes(Base))):
                if getattr(obj, "tenant_id", None) in (None, ""):
                    obj.tenant_id = tid
                elif obj.tenant_id != tid:
                    raise TenantMismatch(f"{type(obj).__name__} belongs to another company than this session's.")

    @event.listens_for(Session, "after_begin")
    def _db_setting(db, transaction, connection):
        if connection.dialect.name != "postgresql":
            return
        tid = db.info.get(KEY)
        connection.execute(text("SELECT set_config('app.tenant_id', :t, true), set_config('app.bypass_rls', :b, true)"),
                           {"t": tid or "", "b": "on" if db.info.get(UNSCOPED) else "off"})


def _reads_company_data(state, Base) -> bool:
    """Does the statement touch a company table anywhere, including in a count, a subquery or an EXISTS, where no mapped row is returned?"""
    mappers = [m for m in Base.registry.mappers if "tenant_id" in m.columns]  # this product's own models only
    tables = {m.local_table for m in mappers}
    try:
        if any(m in mappers for m in state.all_mappers):
            return True
        return any(isinstance(el, TableClause) and el._deannotate() in tables for el in visitors.iterate(state.statement))
    except Exception:  # pragma: no cover - be strict when unsure
        return True


def enable_rls(bind, tables, column: str = "tenant_id") -> None:
    """PostgreSQL row-level security for the given table names (from an Alembic revision). A no-op on other databases."""
    if bind.dialect.name != "postgresql":
        return
    for t in tables:
        bind.execute(text(f'ALTER TABLE "{t}" ENABLE ROW LEVEL SECURITY'))
        bind.execute(text(f'ALTER TABLE "{t}" FORCE ROW LEVEL SECURITY'))
        bind.execute(text(f'DROP POLICY IF EXISTS aadi_tenant_isolation ON "{t}"'))
        bind.execute(text(
            f'CREATE POLICY aadi_tenant_isolation ON "{t}" USING ({column} = current_setting(\'app.tenant_id\', true) OR current_setting(\'app.bypass_rls\', true) = \'on\') '
            f'WITH CHECK ({column} = current_setting(\'app.tenant_id\', true) OR current_setting(\'app.bypass_rls\', true) = \'on\')'))


def disable_rls(bind, tables) -> None:
    if bind.dialect.name != "postgresql":
        return
    for t in tables:
        bind.execute(text(f'DROP POLICY IF EXISTS aadi_tenant_isolation ON "{t}"'))
        bind.execute(text(f'ALTER TABLE "{t}" NO FORCE ROW LEVEL SECURITY'))
        bind.execute(text(f'ALTER TABLE "{t}" DISABLE ROW LEVEL SECURITY'))


def tenant_tables(Base) -> list[str]:
    return sorted(m.local_table.name for m in Base.registry.mappers if "tenant_id" in m.columns)
