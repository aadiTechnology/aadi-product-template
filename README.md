# Aadi product template

The starting point for every new Aadi product (for example **Digital Marketing**). It already does everything the platform requires before a product has any business feature of its own:

| Done for you | How |
|---|---|
| Sign in through Aadi Identity (OIDC, PKCE) | `aadi_platform.oidc.RelyingParty` (the kit), routes in `app/main.py` |
| A session, with the membership **checked on every request** | `current_person()`: a suspension takes effect on the next click |
| Refuses a person the product has no record for; never creates a person, role or company from a token | `store.link()` returns `None` |
| Identity change events (signed, replay-safe, idempotent) | `POST /identity/events`, `aadi_platform.events.EventReceiver` |
| What the company may use (plan, features, limits) | `identity.entitlements(company)`, cached 5 minutes |
| Calling Identity with a service token (enrol people, seats, snapshot) | `aadi_platform.identity_client.IdentityClient` |
| Error envelope, correlation id, JSON logs | `aadi_platform.standard` |
| Unsafe configuration refused at start | `app/config.py` |
| Health endpoint, Dockerfile, Coolify compose, CI | `/health`, `Dockerfile`, `docker-compose.coolify.yml`, `.github/workflows/ci.yml` |

Proven end to end against a real running Identity (`architecture-program/ops/e2e_template.py` in the platform folder): sign in, refusal of an unknown person, the plan read, and a suspension in Identity stopping the person within seconds.

## Start a new product (about a day to a working sign-in)

1. **Copy this folder** to a new repository in the `aadiTechnology` organisation. Rename `PRODUCT_KEY` (for example `digital-marketing`).
2. **Pick the pattern** (ADR-004): a new product uses **Native**: Identity's person id (`sub`) and company id (`tid`) ARE your keys. Put `tenant_id NOT NULL` on every table, filter in one place, add PostgreSQL row-level security, and write cross-tenant tests (Product Onboarding Checklist, section Tenant isolation).
3. **Replace `app/store.py`** with your database. Keep its three rules (no person created from a token, restrict-only events, each event applied once).
4. **Database:** a new database and login on the standalone PostgreSQL resource (`aadi-platform-postgres` in Coolify). Never put tables in the `postgres` database.
5. **Register in Identity** (platform admin): the product (key, initiate URL = `<app>/auth/login`), an OAuth client (`<key>-web`, redirect `<app>/auth/callback`, logout return `<app>/`), the product's webhook URL (`<app>/identity/events`) and secret, and, to call Identity, a service client for audience `Aadi Identity` (scopes you need: `identity:enrol`, `identity:remove`, `identity:seats`, `identity:snapshot`, `identity:entitlements`).
6. **Plans:** define the product's plans and features in Identity (`/admin` > Plans). Check `features` in your code through `identity.entitlements`.
7. **Set the variables** in `.env.example` in Coolify. Compose passes them explicitly, so a new variable must also be added to `docker-compose.coolify.yml`.
8. **Run the checks:** `pytest` (includes the kit-integrity test), then the Product Onboarding Checklist, then a pilot company.
9. **Updating the kit:** in the kit repository bump the version, then `python tools/vendor.py install --into .` here. Never edit `aadi_platform/` by hand (a test fails if you do).

## Run it locally

```bash
python -m venv .venv && .venv/Scripts/pip install -r requirements-dev.txt
.venv/Scripts/python -m pytest -q
# against a local Identity (see platform ops/staging_gate.ps1):
IDENTITY_ISSUER=http://localhost:8010 IDENTITY_CLIENT_ID=<key>-web APP_BASE_URL=http://localhost:8400 SESSION_SECRET=<32+ chars> APP_ENV=development \
  ALLOWED_EMAILS=you@example.com .venv/Scripts/python -m uvicorn app.main:factory --factory --port 8400
```
