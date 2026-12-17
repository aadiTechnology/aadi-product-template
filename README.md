# Aadi product template

The starting point for every new Aadi product (for example **Digital Marketing**). It already does everything the platform requires before a product has any business feature of its own:

| Done for you | How |
|---|---|
| Sign in through Aadi Identity (OIDC, PKCE) | `aadi_platform.oidc.RelyingParty` (the kit), routes in `app/main.py` |
| A session, with the membership **checked on every request** | `current_person()`: a suspension takes effect on the next click |
| People and roles (organization kit): first person is the administrator, others are added by email, roles and capabilities per company, activity log | `app/org.py`, `app/store.py`, `/api/org/*`, the People and roles page |
| Refuses a person the product has no record for; never creates a person, role or company from a token | `store.link()` returns `None` |
| Identity change events (signed, replay-safe, idempotent) | `POST /identity/events`, `aadi_platform.events.EventReceiver` |
| What the company may use (plan, features, limits) | `identity.entitlements(company)`, cached 5 minutes |
| Calling Identity with a service token (enrol people, seats, snapshot) | `aadi_platform.identity_client.IdentityClient` |
| Error envelope, correlation id, JSON logs | `aadi_platform.standard` |
| Unsafe configuration refused at start | `app/config.py` |
| Health endpoint, Dockerfile, Coolify compose, CI | `/health`, `Dockerfile`, `docker-compose.coolify.yml`, `.github/workflows/ci.yml` |
| A web app that looks like every Aadi product: shell, menu (drawer on phones), sign-in page, company theme, Appearance page | `frontend/` (React + the vendored Aadi UI kit); the Dockerfile builds it and the API serves it |
| A company's look and feel (name, logo, colours, font, layout), validated the same on server and app | `GET/PUT/DELETE /api/ui-config` (`aadi_platform.ui_config`); with a database use `aadi_org.uiconfig` (same routes, stored per company) |

Proven end to end against a real running Identity (`architecture-program/ops/e2e_template.py` in the platform folder): sign in, refusal of an unknown person, the plan read, and a suspension in Identity stopping the person within seconds.

## Start a new product (about a day to a working sign-in)

1. **Copy this folder** to a new repository in the `aadiTechnology` organisation. Rename `PRODUCT_KEY` (for example `digital-marketing`).
2. **Pick the pattern** (ADR-004): a new product uses **Native**: Identity's person id (`sub`) and company id (`tid`) ARE your keys. Put `tenant_id NOT NULL` on every table, filter in one place, add PostgreSQL row-level security, and write cross-tenant tests (Product Onboarding Checklist, section Tenant isolation).
3. **Tenant isolation that fails closed (already wired):** `app/main.py` installs `aadi_org.tenancy.install_guard(Base)` and scopes each request's session to the signed-in company. Every query then filters by the signed-in company automatically (a query with no company set raises instead of leaking), a row for another company cannot be saved, and `enable_rls` adds PostgreSQL row-level security as a second wall. `tests/test_isolation.py` has the cross-company tests and the PostgreSQL policy test: keep them and add one per new table.
4. **Database logins (needed for row-level security):** the owner login (`DATABASE_ADMIN_URL`) runs the Alembic migrations and grants rights to the product login on every start (`python -m app.schema`); the product runs as an ordinary login with `GRANT USAGE ON SCHEMA public` and `GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES`. Never run the product as the owner or a superuser: both skip the policy. `docs/NEW_PRODUCT_PROOF.md` shows the whole path on a sample feature (notes) and what is still open.
5. **People and roles are already wired** (`app/org.py`, `app/store.py`, from aadi-org-kit): the first person of a company to sign in becomes its administrator, everyone else is added by an administrator on the People and roles page, roles hold capabilities, and a suspension or a closed subscription from Identity stops a person on their next request. Edit `CAPABILITIES` and `ROLES` in `app/org.py` for your product, and keep the three rules in `app/store.py` (no person created from a token, restrict-only events, each event applied once).
6. **Database:** a new database and login on the standalone PostgreSQL resource (`aadi-platform-postgres` in Coolify). Never put tables in the `postgres` database.
7. **Register in Identity** (platform admin): the product (key, initiate URL = `<app>/auth/login`), an OAuth client (`<key>-web`, redirect `<app>/auth/callback`, logout return `<app>/`), the product's webhook URL (`<app>/identity/events`) and secret, and, to call Identity, a service client for audience `Aadi Identity` (scopes you need: `identity:enrol`, `identity:remove`, `identity:seats`, `identity:snapshot`, `identity:entitlements`).
8. **Plans:** define the product's plans and features in Identity (`/admin` > Plans). Check `features` in your code through `identity.entitlements`.
9. **Set the variables** in `.env.example` in Coolify. Compose passes them explicitly, so a new variable must also be added to `docker-compose.coolify.yml`.
10. **Run the checks:** `pytest` (includes the kit-integrity test), then the Product Onboarding Checklist, then a pilot company.
11. **Updating the kits:** in the kit repository bump the version, then `python tools/vendor.py install --into .` here. Never edit `aadi_platform/` by hand (a test fails if you do). The web kit: `node <aadi-ui-libraries>/tools/vendor.mjs install web frontend/src/aadi-ui`. To see every product's copy at a glance: `python aadi-platform-kit/tools/kits_status.py`.

## Changing the database (Alembic)

`alembic/versions/0001_initial.py` builds everything. To change a table: edit the model in `app/models.py`, then add a revision (`alembic revision -m "what changed"` with `DATABASE_ADMIN_URL` set, or write it by hand), and run `python -m app.schema`.
- **New table with a `tenant_id`:** call `tenancy.enable_rls(op.get_bind(), ["table"])` in the same revision, and add the name to your revision's table list. `tests/test_migrations.py` fails if you forget.
- **New capability:** add it to `app/org.py` and call `aadi_org.migration.grant_to_system_roles(op.get_bind(), {"admin": ["x.manage"]})` in the revision, because roles are stored per company.
- **The tests compare the models with the migrations** on PostgreSQL, so a model changed without a revision fails the build.

## The web app

```bash
cd frontend && npm install --legacy-peer-deps && npm run dev      # http://localhost:5176, proxies /api and /auth to the API on :8400
```
Add a page = one entry in `App.tsx` plus your calls in `api.ts`. Use the kit's `Section`, `FormGrid`, `DataTable`, `StatusChip`, `ConfirmDialog`, `PromptDialog`: they already handle phones, tablets, landscape and the company's theme. Do not write new CSS for forms or tables.

## Run it locally

```bash
python -m venv .venv && .venv/Scripts/pip install -r requirements-dev.txt
.venv/Scripts/python -m pytest -q
# against a local Identity (see platform ops/staging_gate.ps1):
IDENTITY_ISSUER=http://localhost:8010 IDENTITY_CLIENT_ID=<key>-web APP_BASE_URL=http://localhost:8400 SESSION_SECRET=<32+ chars> APP_ENV=development \
  DATABASE_URL=sqlite:///dev.db .venv/Scripts/python -m uvicorn app.main:factory --factory --port 8400
```
