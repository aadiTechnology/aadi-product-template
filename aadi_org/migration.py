"""Create and drop the kit's tables from a product's Alembic revision, without repeating the column definitions:

    from aadi_org import migration
    from app.org import M
    def upgrade():  migration.create_tables(op.get_bind(), M)
    def downgrade(): migration.drop_tables(op.get_bind(), M)

Idempotent: tables that already exist are left alone."""
from __future__ import annotations


def _ordered(M):
    return [M.Department, M.Role, M.Member, M.Audit]  # departments and roles before the members that point at them


def create_tables(bind, M) -> None:
    for model in _ordered(M):
        model.__table__.create(bind, checkfirst=True)


def drop_tables(bind, M) -> None:
    for model in reversed(_ordered(M)):
        model.__table__.drop(bind, checkfirst=True)


def create_ui_config_table(bind, UiConfig) -> None:
    """The company look-and-feel table (aadi_org.uiconfig). Give UI_CAPABILITY to the administrator role in the same revision (see grant_to_system_roles)."""
    UiConfig.__table__.create(bind, checkfirst=True)


def grant_to_system_roles(bind, grants: dict[str, list[str]]) -> None:
    """Add capabilities to the built-in roles of companies that already exist, e.g. grant_to_system_roles(bind, {"admin": ["settings.manage"]}).
    Roles are stored per company, so a new capability needs this in the same migration. Custom roles are never touched."""
    import json

    import sqlalchemy as sa
    for rid, key, caps in bind.execute(sa.text("SELECT id, key, caps FROM org_roles WHERE is_system")).fetchall():
        caps = caps if isinstance(caps, list) else json.loads(caps or "[]")
        have = {c.split(":")[0] for c in caps}
        new = list(caps) + [c for c in grants.get(key, []) if c.split(":")[0] not in have]
        if new != caps:
            bind.execute(sa.text("UPDATE org_roles SET caps = CAST(:c AS JSON) WHERE id = :i"), {"c": json.dumps(new), "i": rid})
