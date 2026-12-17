"""initial: notes, Identity event bookkeeping, the organization kit's tables, the company look, and row-level security

Revision ID: 0001
Revises:
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

from aadi_org import migration, tenancy
from app.org import M
from app.models import TenantUiConfig

revision: str = "0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Every table that holds a company's data: the policy keeps one company's rows from another, even for a query that skips the application.
TENANT_TABLES = ["notes", "closed_companies", "tenant_ui_config", "org_departments", "org_roles", "org_members", "org_audit"]


def upgrade() -> None:
    bind = op.get_bind()
    op.create_table("notes", sa.Column("id", sa.String(36), primary_key=True), sa.Column("tenant_id", sa.String(64), nullable=False),
                    sa.Column("author", sa.String(200), nullable=False), sa.Column("body", sa.String(500), nullable=False), sa.Column("created_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_notes_tenant_id", "notes", ["tenant_id"])
    op.create_table("processed_events", sa.Column("id", sa.String(100), primary_key=True), sa.Column("at", sa.DateTime(timezone=True), nullable=False))
    op.create_table("closed_companies", sa.Column("tenant_id", sa.String(64), primary_key=True), sa.Column("at", sa.DateTime(timezone=True), nullable=False))
    migration.create_tables(bind, M)  # people, roles, departments, activity (aadi-org-kit)
    migration.create_ui_config_table(bind, TenantUiConfig)
    tenancy.enable_rls(bind, TENANT_TABLES)


def downgrade() -> None:
    bind = op.get_bind()
    tenancy.disable_rls(bind, TENANT_TABLES)
    migration.drop_tables(bind, M)
    op.drop_table("tenant_ui_config")
    for t in ("closed_companies", "processed_events", "notes"):
        op.drop_table(t)
