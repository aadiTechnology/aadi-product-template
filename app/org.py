"""People, roles and what each role may do, from the organization kit (aadi-org-kit): the same in every Aadi product.

Capabilities are what code checks; roles are data per company, seeded from ROLES the first time a company signs in and editable by the company's administrator
(People and roles page). The first person of a company to sign in becomes its administrator; everyone else must be added by an administrator first (by email),
so Identity vouching for someone never creates an account by itself.

Add your own capabilities and roles here. Every NEW capability also needs a migration that gives it to the built-in roles of companies that already exist
(`aadi_org.migration.grant_to_system_roles`), because roles are stored per company."""
from aadi_org.catalog import Capability, ProductCatalog, RoleDef
from aadi_org.models import build_models
from aadi_org.uiconfig import UI_CAPABILITY

from .models import Base

M = build_models(Base)  # the kit's tables (departments, roles, members, activity) on this product's Base: they carry tenant_id, so the guard covers them

CAPABILITIES = [
    Capability("notes.view", "See notes", (), "notes"),
    Capability("notes.write", "Add notes", (), "notes"),
    Capability("notes.manage", "Delete anyone's notes", (), "notes"),
    UI_CAPABILITY,
]
ROLES = [
    RoleDef("admin", "Administrator", description="Everything, including people, departments, roles and the company's look"),
    RoleDef("member", "Member", ("notes.view", "notes.write"), "Reads and adds notes"),
]
CATALOG = ProductCatalog("template", CAPABILITIES, ROLES, admin_role="admin", default_role="member", features={"notes": "Notes", "settings": "Settings"})
