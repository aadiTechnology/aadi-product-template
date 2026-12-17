"""A company's look and feel as a drop-in feature: one table, one capability, and GET/PUT/DELETE /ui-config. The same in every product.

    UiConfig = build_ui_model(Base)                                  # table tenant_ui_config
    migration.create_ui_config_table(op.get_bind(), UiConfig)         # from an Alembic revision
    router = create_ui_config_router(get_db=..., user=current_user, manager=require_cap(UI_CAPABILITY.key), Model=UiConfig, audit=my_audit)

``user`` and ``manager`` are the product's dependencies; they return an object with ``tenant_id``, ``email`` / ``user_id`` and ``can(capability)``.
``manager`` must refuse anyone without the capability. Give the capability to the administrator role (see UI_CAPABILITY and ``grant_sql_roles`` in migration).
Validation is aadi_platform.ui_config (generated from the UI library's schema), so server and apps agree."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any, Callable

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import JSON, DateTime, String, select
from sqlalchemy.orm import Mapped, mapped_column

from aadi_org.catalog import Capability

UI_CAPABILITY = Capability("settings.manage", "Change the company's look and feel (name, logo, colours, layout)", (), "settings")
_CACHE: dict = {}


def build_ui_model(Base, table: str = "tenant_ui_config"):
    key = (id(Base), table)
    if key in _CACHE:
        return _CACHE[key]

    class TenantUiConfig(Base):
        """One row per company; validated against the shared schema before it is stored."""
        __tablename__ = table
        tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True)
        config: Mapped[dict] = mapped_column(JSON, default=dict)
        updated_by: Mapped[str] = mapped_column(String(200), default="")
        updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    _CACHE[key] = TenantUiConfig
    return TenantUiConfig


def create_ui_config_router(*, get_db: Callable, user: Callable, manager: Callable, Model, audit: Callable[[Any, Any, str, dict], None] | None = None) -> APIRouter:
    try:
        from aadi_platform import ui_config  # the platform kit's validator and schema
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("The UI configuration needs aadi_platform (the platform kit, version 0.2.0 or later) in the product.") from exc
    router = APIRouter(tags=["ui-config"])
    version = ui_config.SCHEMA["schemaVersion"]

    def note(db, u, action, **detail):
        if audit:
            audit(db, u, action, detail)

    @router.get("/ui-config")
    def get_cfg(u=Depends(user), db=Depends(get_db)):
        """The signed-in person's company configuration (the tenant layer). Look-and-feel only, safe to show any signed-in person."""
        row = db.scalar(select(Model).where(Model.tenant_id == u.tenant_id))
        return {"config": row.config if row else {}, "schema_version": version, "can_edit": u.can(UI_CAPABILITY.key)}

    @router.put("/ui-config")
    async def put_cfg(request: Request, u=Depends(manager), db=Depends(get_db)):
        raw = await request.body()
        if len(raw) > ui_config.MAX_BYTES:
            raise HTTPException(413, "That configuration is too large.")
        try:
            body = json.loads(raw or b"null")
        except ValueError:
            raise HTTPException(400, "The request is not valid JSON.") from None
        config = body.get("config") if isinstance(body, dict) else None
        if not isinstance(config, dict):
            raise HTTPException(422, 'Send {"config": {...}}.')
        problems = ui_config.validate("tenant", config)
        if problems:
            raise HTTPException(422, ui_config.problems_text(problems))
        row = db.scalar(select(Model).where(Model.tenant_id == u.tenant_id))
        if row is None:
            row = Model(tenant_id=u.tenant_id, config=config)
            db.add(row)
        row.config, row.updated_by, row.updated_at = config, getattr(u, "email", "") or u.user_id, datetime.now(timezone.utc)
        note(db, u, "ui_config.updated", settings=sorted(p for p, _ in ui_config.flatten(config)))
        db.commit()
        return {"config": row.config, "schema_version": version, "can_edit": True}

    @router.delete("/ui-config", status_code=204)
    def reset_cfg(u=Depends(manager), db=Depends(get_db)):
        row = db.scalar(select(Model).where(Model.tenant_id == u.tenant_id))
        if row is not None:
            db.delete(row)
            note(db, u, "ui_config.reset")
            db.commit()

    return router
