# PG ERP Backend

New developer: start with [../PG_ERP_DEVELOPER_HANDOVER.md](../PG_ERP_DEVELOPER_HANDOVER.md). On machines without the Windows restriction below, use `uv sync` and `uv run ...` instead of `scripts/run.ps1`.

FastAPI + SQLAlchemy 2 + PostgreSQL (Supabase). Serves the PG ERP mobile app (`../mobile`) over `/api/v1`.

**Status (1 Dec 2026):**
- **Done:** modular foundation, auth, and all 40 v0.1.0 operations with business isolation (42 tests as of 3 Dec 2026).
- **Connected to Supabase** (session pooler, read-only verified):
  - The models match the existing schema exactly: soft delete through `is_deleted`, sessions in `auth_sessions`, per-table timestamps (`docs/database/EXISTING_SCHEMA.md`).
  - Every model and scoped query was run read-only against the real database, and all of them passed (`scripts/run.ps1 verify-readonly`).
- **Migrations applied on 1 Dec 2026, with approval:**
  - `0001`: the baseline (stamp only, no schema change).
  - `0002`: enables Row Level Security on all public tables and revokes every privilege from Supabase's `anon` and `authenticated` roles.
  - Verified afterwards: no public tables are reachable by the API roles, the backend works, and the old Render backend is unaffected.
- Run `scripts/run.ps1 check-exposure` any time; it's read-only. **Supabase's default privileges grant those roles TRUNCATE, TRIGGER and REFERENCES on new public tables**, so every future migration that creates a table must also enable RLS and revoke them.

## Architecture

```
app/
  main.py                 app factory: middleware, error handlers, routers
  core/                   config (env), database (engine/session/pooling), security (Argon2, JWT, refresh tokens),
                          permissions (roles, Principal), exceptions (envelope errors), responses (envelope), logging
  api/deps.py             DB session, current user (token → DB re-check), require_manager / require_super_admin
  api/v1/router.py        mounts every module router under /api/v1
  common/                 models (Base, ids, timestamps), schemas (Upsert/Record bases),
                          crud (generic tenant-aware service + router factory), scoping (business isolation)
  modules/<name>/         models · schemas · service (business rules) · router (· repository where needed)
     auth tenants users roles permissions user_roles role_permissions
     properties buildings floors rooms beds room_amenities health
  models.py               imports all models (Alembic + tests)
migrations/               Alembic: 0001 baseline (stamp only), 0002 RLS lock-down. Current version: 0002
scripts/                  run.ps1 · contract, read-only DB inspection, deployment verification and test-data scripts
tests/                    pytest. Runs on in-memory SQLite, never on Supabase
```

**Request flow:**
1. A router validates the request with a Pydantic schema.
2. A dependency checks the token and resolves the caller from the database.
3. The service applies the business rules.
4. The query is restricted to the caller's business.
5. The response goes out in the envelope.

**To add a module:** create `modules/<name>/` (models, schemas, service, router), import its model in `app/models.py`, include its router in `api/v1/router.py`, and add a migration and tests.

## API contract

- **Paths, methods, path and query parameters, and request bodies** are identical to `../docs/openapi-v0.1.0.json`. `scripts/run.ps1 contract` checks this; the current result is **0 differences across 40 operations**.
- **Envelope:** `{ "success", "message", "errorMessage", "data" }`. The 401 and 422 messages are copied word for word from the live API.
- **`data` shapes:** undocumented in v0.1.0, now typed in Swagger:
  - a list returns an array of records;
  - `?id=` returns one record;
  - POST returns the saved record;
  - DELETE returns `null`.
  Records carry every request field plus `id`, `created_at` and `updated_at`. Passwords are never returned.
- **Login and refresh `data`:** `{ access_token, refresh_token, token_type, expires_in, user: { id, full_name, email, tenant_id, roles[] } }`. These are the fields the mobile app already reads.
- **Updates:** POST with an `id` updates only the fields you send; nothing is wiped by omission.
- **Deletes are soft:** `is_deleted = true`, and the row and its history are kept. Deleted rows never appear in responses, and children of a deleted parent are hidden too. A parent that still has **active** children is refused with 409 ("Remove its buildings first."). Codes become reusable after a delete, because the unique indexes only cover active rows.
- **New, additive endpoints:**
  - `GET /api/v1/auth/me`: current user, role and business.
  - `GET /health/database`: database reachability.

## Security and business isolation

- **Business scope:** every business query is limited to the caller's business (`tenant_id` from the server, never from the body). Buildings, floors, rooms, beds and amenities are limited through their property. Another business's records answer **404**, so ids can't be probed.
- **Roles:**
  - `owner` / `admin` manage their own business.
  - `resident` gets **403** on management endpoints.
  - `super_admin` manages businesses, roles and permissions.
- **Passwords:** Argon2id; existing bcrypt hashes are still accepted.
- **Access tokens:** 15-minute JWT. The user is re-checked in the database on every request, so a deactivated user loses access immediately.
- **Refresh tokens:** random values stored only as SHA-256 hashes, rotated on every use. Reusing an old one revokes all of that user's sessions.

## Deployment

**Staging service:** `pg-erp-api-v2`, **https://pg-erp-api-v2.onrender.com** (Render, Singapore, free plan). It was created from `../render.yaml` on 3 Dec 2026 and runs commit `675cf4e`.
- **Separate from production:** the live backend at `pg-erp.onrender.com` is untouched, and the mobile app still points at it.
- **Settings:** the DB credentials were entered in the Render dashboard. `JWT_SECRET` was generated by Render. Automatic deploys are off, and no migrations run on deploy.
- **Verifying a deployment** (read-only, no credentials): `python scripts/verify_deployment.py <url>`. It checks health, database health, the auth and validation errors, all 40 v0.1.0 operations, and that no secrets appear in the OpenAPI document.

## Configuration

Copy `.env.example` to `.env`. **Never commit `.env`**; it's in `.gitignore`.

| Variable | Purpose |
|---|---|
| `DB_HOST`, `DB_PORT`, `DB`, `DB_USER`, `DB_PASSWORD` | Supabase Postgres. Use the **session pooler** (port 5432) for a long-running server. The transaction pooler (6543) works too; prepared statements are switched off automatically. |
| `DB_SSLMODE` | `require` (default) |
| `DB_POOL_SIZE`, `DB_MAX_OVERFLOW` | 5 + 5 by default. Keep the total under Supabase's connection limit. |
| `JWT_SECRET` | 64+ random characters; required in production |
| `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS` | 15 / 30 |
| `ENVIRONMENT` | `development` / `production` |
| `CORS_ORIGINS` | Only for browser clients. The mobile app doesn't need it. |

## Running (Windows)

Windows **Application Control** on the development PC blocks `.venv\Scripts\python.exe`, so `scripts/run.ps1` runs the uv-managed interpreter directly and loads packages from `.venv`. Caches stay on E:.

```powershell
.\scripts\run.ps1 setup        # first time: Python 3.12 + dependencies
.\scripts\run.ps1 test         # 42 tests, in-memory DB
.\scripts\run.ps1 lint
.\scripts\run.ps1 contract     # v0.1.0 contract check
.\scripts\run.ps1 inspect-db   # READ-ONLY Supabase inspection → docs/database/EXISTING_SCHEMA.md
.\scripts\run.ps1 serve        # http://127.0.0.1:8000/docs
```

On machines without that restriction, the usual `uv run pytest` / `uv run uvicorn app.main:app` also work.

## Database safety rules

- The app never creates tables automatically on Supabase. Only the tests do, and only on their in-memory database.
- `inspect-db` opens a **read-only** session and writes a schema report with no credentials.
- Migrations are written after the inspection, reviewed as SQL (`.\scripts\run.ps1 alembic upgrade head --sql`), and applied only with approval. They are never destructive.
