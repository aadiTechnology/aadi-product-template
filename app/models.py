"""The product's tables. Every table that holds a company's data has a tenant_id column: the guard (aadi_org.tenancy) filters and checks it for you."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from aadi_org.uiconfig import build_ui_model
from sqlalchemy import DateTime, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def now() -> datetime:
    return datetime.now(timezone.utc)


class Note(Base):
    """The sample feature. Replace with your own: keep tenant_id and the uuid key."""
    __tablename__ = "notes"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    tenant_id: Mapped[str] = mapped_column(String(64), index=True)
    author: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ProcessedEvent(Base):
    """An Identity change event already applied (each is applied once). Not company data: no tenant_id."""
    __tablename__ = "processed_events"
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ClosedCompany(Base):
    """A company whose subscription is not active: its people are refused until Identity says it is active again."""
    __tablename__ = "closed_companies"
    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


TenantUiConfig = build_ui_model(Base)  # the company's look and feel (same table and routes in every product)
