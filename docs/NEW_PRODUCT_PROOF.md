# Proof run: a second product from this template (2026-12-17)

A trivial product ("Notes shared inside one company") was built from this template to find out what a new product still has to write by hand. Result: sign-in, two companies in one database, no tenant filter written anywhere, the company look and feel, and a responsive web page, with 19 backend tests (including PostgreSQL row-level security on a real database) and 18 browser checks (Chrome, Firefox, WebKit; laptop, phone portrait, phone landscape).

**What the product wrote itself:** `app/models.py` (one table), `app/notes.py` (about 40 lines), `frontend/src/Notes.tsx` (about 35 lines), and one line each to mount the router and the page.

**Friction found, and what was done**
| Finding | Action |
|---|---|
| The template kept the company look in memory, duplicating what the org kit already offers | Replaced by `aadi_org.uiconfig` (database table, same routes) |
| No database, tenant guard or row-level security wiring | Added: `app/models.py`, `app/schema.py`, the guard installed and the session scoped per request in `app/main.py` |
| Roles are still demo roles (`admin`/`member` from environment variables), not the org kit's people, departments and roles | **Open**: wire `aadi_org` Members and the role matrix; needs a decision on whether every product gets them by default |
| No Alembic; the database was created straight from the models | **Closed**: `alembic/versions/0001_initial.py` (the whole schema with row-level security), `python -m app.schema` runs it as the owner login on every start and grants the product login its rights; tests compare models with migrations and check the policy on every company table. Verified by starting the built image as a production container against a fresh PostgreSQL database. |
| Row-level security needs two database logins: the owner creates tables, the product runs as an ordinary login with schema usage and table grants | Documented in README step 4; the test shows the exact grants |
| A link-styled `Button` is a link for screen readers and tests, not a button | Noted in the browser test |
| Mock routes written as `**/api/notes**` do not match `/api/notes/<id>` | Use a regular expression in browser tests |
