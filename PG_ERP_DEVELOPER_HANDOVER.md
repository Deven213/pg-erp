# PG ERP — Developer Handover

**For:** a developer joining the project and setting it up on their own computer.
**Written:** 3 Dec 2026, against commit `b2bd6e3` on `main`. All commands, paths, URLs and versions here were checked against the repository on that date.
**Contains no secrets.** Passwords, database credentials, JWT secrets and test-account logins are never written in this repository. Section C.4 explains how to get them.

Supporting reference documents (linked from the sections below rather than repeated):

| Document | What it holds |
|---|---|
| [README.md](README.md) | One-page overview and quick start |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Diagrams, request flow, folder-by-folder code map |
| [docs/API_AND_DATABASE.md](docs/API_AND_DATABASE.md) | Every endpoint with its access rule; every table and relationship |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Render services, environment variables, safe deploy and verify steps |
| [docs/DEVELOPMENT_GUIDELINES.md](docs/DEVELOPMENT_GUIDELINES.md) | Rules, branching, and step-by-step checklists for adding features |
| [backend/README.md](backend/README.md) | Backend contract, security model, configuration table |
| [mobile/README.md](mobile/README.md), [mobile/AGENTS.md](mobile/AGENTS.md) | Mobile commands and coding rules |
| [backend/docs/database/EXISTING_SCHEMA.md](backend/docs/database/EXISTING_SCHEMA.md) | Generated column-level schema of the live database (no credentials) |

---

## A. Project introduction

**PG ERP** is management software for Indian **Paying-Guest (PG) accommodation** businesses: an owner runs one or more PG properties (buildings → floors → rooms → beds) and, in the future, residents, rent, deposits, complaints and notices.

**Main users**

| User | Uses | Status |
|---|---|---|
| PG owner | Mobile app, management screens | Working (properties, structure) |
| Manager (appointed by owner) | Same management screens as owner | Working |
| Accountant, caretaker | — | Role exists in the database; the app shows "role not supported yet" |
| Resident | Mobile app, resident screens | Screens are placeholders; no resident role or API yet |
| Super admin (platform operator) | API only | No mobile screens |

**Current development status (verified 3 Dec 2026)**

- **Mobile app** (`mobile/`): sign-in, session restore, token refresh, role routing, owner dashboard, property list/details, 4-step add/edit property form, property switcher, Deep Teal design system. Most other modules are placeholders that say which API is missing (`mobile/src/constants/modules.ts`).
- **New backend** (`backend/`): FastAPI service implementing all **40 operations** of the v0.1.0 API contract (`docs/openapi-v0.1.0.json`) plus 2 additive endpoints, with business isolation and role checks. Deployed as the **staging** service `pg-erp-api-v2`.
- **Old backend**: `https://pg-erp.onrender.com`. A different codebase that is **not in this repository**. It is still live and is what **production builds** of the app use.
- **Database**: one Supabase PostgreSQL database, shared by the old and new backends. Schema migration version `0002`.

**Tech stack**

| Layer | Technology (versions from `package.json` / `pyproject.toml`) |
|---|---|
| Mobile | Expo SDK ~58.0.26, React Native 0.88.1, React 19.3.0, TypeScript ~6.0.3, React Navigation 7, TanStack Query 5, Zustand 5, axios, react-hook-form + zod 4, i18next, expo-secure-store |
| Mobile tests | Jest ~30.5.2 with jest-expo, React Native Testing Library, ESLint 9 |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2 (sync), psycopg 3, Alembic, pydantic-settings, PyJWT, pwdlib (Argon2 + bcrypt), uvicorn. Managed with **uv** (`uv.lock`); `requirements.txt` is exported for Render |
| Backend tests | pytest + httpx on an in-memory SQLite database; ruff for lint/format |
| Database | Supabase PostgreSQL 17, reached through the Supabase session pooler with SSL |
| Hosting | Render (Singapore region, free plan) |
| Source control | GitHub `Deven213/pg-erp` (public), single branch `main` |

**Repository layout**

```
E:\pg\                          (repository root; any folder name works on your machine)
  PG_ERP_DEVELOPER_HANDOVER.md  this document
  README.md                     overview
  render.yaml                   Render Blueprint for the new backend
  backend/                      new FastAPI backend
  mobile/                       Expo / React Native app
  docs/                         API contract (openapi-v0.1.0.json), analyses, design history, these reference docs
  prototype/, share/, pg-erp-wireframes.html   approved UI wireframes (static HTML, not part of the app)
  .build-cache/                 (git-ignored) local caches on the original PC; not needed by you
```

---

## B. System architecture

```mermaid
flowchart LR
  subgraph Phone["Phone / emulator"]
    APP["PG ERP mobile app<br/>(Expo, React Native)"]
  end
  subgraph Render["Render (Singapore)"]
    V2["pg-erp-api-v2<br/>NEW backend (this repo)<br/>staging"]
    OLD["pg-erp<br/>OLD backend (not in this repo)<br/>production"]
  end
  subgraph Supabase["Supabase (Tokyo pooler)"]
    PG[("PostgreSQL 17<br/>public schema, RLS on")]
  end
  APP -- "HTTPS JSON /api/v1<br/>development builds" --> V2
  APP -. "HTTPS JSON /api/v1<br/>production builds" .-> OLD
  V2 -- "SQLAlchemy + psycopg<br/>SSL, session pooler" --> PG
  OLD --> PG
```

- **Mobile → API:** HTTPS JSON. The app never connects to PostgreSQL directly and holds no database credentials. Its only configuration is the public API base URL (`EXPO_PUBLIC_API_BASE_URL`).
- **Authentication:** `POST /api/v1/auth/login` returns a 15-minute access token (JWT) and a refresh token. The app stores both in the device's secure store (`expo-secure-store`) and sends `Authorization: Bearer <access token>`. When the access token is about to expire, or a request returns 401, the app calls `/auth/refresh` once and retries (`mobile/src/api/client.ts`).
- **Authorization:** decided only by the backend. On every request the backend re-reads the user and their roles from the database (role claims in the token are ignored) and checks the endpoint's rule (`backend/app/api/deps.py`). The mobile app hides actions the role cannot perform, but that is convenience, not security.
- **Business (tenant) isolation:** every business has a row in `tenants`; every user belongs to one tenant. Every query is filtered to the caller's tenant on the server (`backend/app/common/scoping.py`). Records of another business answer **404**.
- **Database:** Supabase PostgreSQL. Row Level Security is enabled on every public table and Supabase's public API roles (`anon`, `authenticated`) have no access, so the database is reachable only by the backend's database user.
- **Deployment:** Render runs the backend from `render.yaml`. Deploys are manual. Migrations are never run on deploy.

More diagrams (request lifecycle, mobile navigation tree): [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## C. Development environment setup

### C.1 Required software

| Software | Version | Why | Verified on the original PC |
|---|---|---|---|
| Git | any recent | clone, commit | 2.55.0 |
| Node.js | an LTS release supported by Expo SDK 58 | mobile app | v24.18.0 |
| npm | comes with Node | mobile packages (`package-lock.json` is committed) | 11.16.0 |
| Python | **3.12** (pyproject allows `>=3.12,<3.14`; `.python-version` pins 3.12) | backend | 3.12.14 (uv-managed) |
| uv | current | backend virtual env and dependencies (`uv.lock`) | used via `uv` on PATH |
| Expo Go app | the version matching SDK 58, on your phone | run the app without building | — |
| Android Studio + Android SDK | optional | emulator, or `npm run android` native dev builds | — |
| VS Code (or similar) | optional | editor | — |

Install uv: see https://docs.astral.sh/uv/getting-started/installation/ (one command on Windows, macOS or Linux).

### C.2 Accounts you need

| Account | Needed for | How to get it |
|---|---|---|
| GitHub | clone (repo is public) and push (needs write access) | Ask the project owner (GitHub user `Deven213`) to add you as a collaborator on `Deven213/pg-erp` |
| Expo account | optional; Expo Go works without signing in | Create your own at expo.dev if wanted |
| Supabase | only if you need the dashboard | Ask the owner to invite you to the Supabase project. Not needed for daily work |
| Render | only if you will deploy | Ask the owner to invite you to the Render workspace. Do not deploy without approval |

### C.3 Folder structure on your machine

Clone anywhere, e.g. `C:\dev\pg-erp` or `~/dev/pg-erp`. The paths in this document are relative to the repository root. The only absolute paths in the repo are in `backend/scripts/run.ps1` (`E:\pg\.build-cache\...`), which exists only because of a restriction on the original PC; you do not need that script (see D.6).

### C.4 Credentials: what you need and how to get them safely

| Secret | Used by | Where it goes | How to obtain |
|---|---|---|---|
| Database host, user, password | backend | `backend/.env` (git-ignored) | From the project owner, through a password manager share (e.g. Bitwarden Send, 1Password share link with expiry). **Never** by email, WhatsApp, Slack message, screenshot, or in a Git commit |
| `JWT_SECRET` | backend | `backend/.env` | **Generate your own** for local work: `python -c "import secrets; print(secrets.token_urlsafe(64))"`. Never reuse the Render value |
| Test login (email + password) for the app | you, signing in | your password manager only | Ask the owner for a dev test account, shared the same way as above. The owner's local file of test logins is never committed or shared as a file |
| API base URL | mobile | `mobile/.env.development.local` | Not a secret (public URL, listed in section H) |

Important about the database:

- **There is only one database.** It holds the real business data used by the production (old) backend, plus labelled development test data (`ZZ DEV TEST – Business A/B`, users `devtest.*@example.com`). There is no separate development database yet. Treat every connection as production.
- Recommended before heavy development: the owner creates either a **separate Supabase project for development** or at least a **separate database role for you**, so the production password does not need to be shared. This is not done yet (see section M).
- Backend unit tests never need credentials; they run on an in-memory SQLite database.

---

## D. Backend setup (step by step)

Commands are given for Windows PowerShell first; macOS/Linux equivalents are noted where they differ.

### D.1 Clone

```powershell
git clone https://github.com/Deven213/pg-erp.git
cd pg-erp
```

### D.2 Create the virtual environment and install dependencies

```powershell
cd backend
uv python install 3.12
uv sync --python 3.12
```

`uv sync` creates `backend/.venv` and installs the exact versions in `uv.lock`, including dev tools (pytest, httpx, ruff).

Without uv (fallback): `python -m venv .venv`, activate it, then `pip install -r requirements.txt pytest httpx ruff`. `requirements.txt` contains runtime dependencies only.

### D.3 Configure environment variables

```powershell
Copy-Item .env.example .env     # macOS/Linux: cp .env.example .env
```

Fill in `backend/.env` (never commit it; it is in `backend/.gitignore`):

| Variable | Value |
|---|---|
| `ENVIRONMENT` | `development` |
| `DB_HOST`, `DB_PORT`, `DB`, `DB_USER`, `DB_PASSWORD` | from the owner (C.4). Use the Supabase **session pooler**, port `5432`; database name `postgres` |
| `DB_SSLMODE` | `require` |
| `DB_POOL_SIZE`, `DB_MAX_OVERFLOW` | small, e.g. `2` and `2`; Supabase limits total connections, and the deployed service also uses some |
| `JWT_SECRET` | your own generated value |
| `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS` | `15`, `30` |
| `CORS_ORIGINS` | leave empty (mobile apps do not need CORS) |

### D.4 Run the tests first (no database needed)

```powershell
uv run pytest
uv run ruff check app tests scripts
uv run ruff format --check app tests scripts
```

Expected on commit `b2bd6e3`: **42 passed** (run on 3 Dec 2026). Tests create their own in-memory SQLite database and never touch Supabase.

### D.5 Check the database connection (read-only)

```powershell
uv run python scripts/check_api_exposure.py
```

This opens a read-only session and prints each table's RLS status and the Alembic version. Expected: `alembic version: 0002` and `0 table(s) without RLS, 0 table(s) reachable by public API roles`.

### D.6 Run the backend locally

```powershell
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Health: http://127.0.0.1:8000/health → `{"success": true, "message": "Service is healthy.", ...}`
- Database health: http://127.0.0.1:8000/health/database → `data: {"database": "ok"}`
- Swagger UI: http://127.0.0.1:8000/docs · OpenAPI JSON: http://127.0.0.1:8000/openapi.json

Remember: a locally running backend with real credentials reads and writes the **real** database (C.4).

**Note on `scripts/run.ps1`:** the original Windows PC has Windows Application Control blocking `.venv\Scripts\python.exe`, so `run.ps1` calls the uv-managed interpreter directly and keeps caches on `E:\pg\.build-cache`. Its commands (`setup`, `test`, `lint`, `contract`, `inspect-db`, `verify-readonly`, `check-exposure`, `export-samples`, `write-test`, `serve`, `alembic`) map to the plain `uv run ...` commands above. On your machine use `uv run` directly; `run.ps1` will fail unless an `E:` drive with that layout exists.

### D.7 Other useful backend scripts

| Command (`uv run python ...`) | What it does | Touches the database? |
|---|---|---|
| `scripts/compare_contract.py` | Compares the app's routes with `docs/openapi-v0.1.0.json`. Expected: 40 operations, 0 differences, 2 additive | No |
| `scripts/check_api_exposure.py` | RLS + API-role exposure report, Alembic version | Read-only |
| `scripts/inspect_db.py` | Regenerates `docs/database/EXISTING_SCHEMA.md` | Read-only |
| `scripts/verify_readonly.py` | Runs every model and scoped query against the real database | Read-only |
| `scripts/verify_deployment.py <url>` | 10 checks against a deployed URL (health, auth errors, contract, no leaked secrets). Sends no credentials | No (HTTP only) |
| `scripts/write_test_rollback.py` | Write test inside a transaction that is always rolled back | **Writes, then rolls back. Ask the owner first** |
| `scripts/e2e_live.py` | 57 end-to-end checks against a live URL using dev test accounts | **Writes test records through the API. Ask first** |
| `scripts/dev_test_accounts.py create/status/plan/cleanup` | Creates/lists/removes the labelled dev test businesses and users | **Writes. Owner only; cleanup requires an approved fingerprint** |

---

## E. Mobile app setup

### E.1 Install packages

```powershell
cd mobile
npm ci          # exact versions from package-lock.json (or: npm install)
```

Always add new packages with `npx expo install <package>`, not `npm install <package>`, so the version matches Expo SDK 58.

### E.2 Point your development app at the new backend

A fresh clone has **no** `.env` files for the mobile app (they are git-ignored). Without one, the app falls back to the default in `src/config/env.ts`, which is the **old production backend**. For development, create `mobile/.env.development.local`:

```
EXPO_PUBLIC_API_BASE_URL=https://pg-erp-api-v2.onrender.com
EXPO_PUBLIC_ENABLE_UI_PREVIEW=true
```

To use a backend on your own computer, set `EXPO_PUBLIC_API_BASE_URL=http://<your PC's LAN IP>:8000` and start uvicorn with `--host 0.0.0.0` (a phone cannot reach `127.0.0.1` on your PC; the Android emulator can use `http://10.0.2.2:8000`).

How Expo picks the file (verified against `@expo/env`):

| Mode | Files read, highest priority first |
|---|---|
| Development (`npx expo start`, Expo Go, dev builds) | `.env.development.local`, `.env.local`, `.env.development`, `.env` |
| Production (release / export builds) | `.env.production.local`, `.env.local`, `.env.production`, `.env` |

So `.env.development.local` affects development only. **Never create `.env.local`** (it would also apply to production builds) and never change the production URL without approval (section O). `EXPO_PUBLIC_ENABLE_UI_PREVIEW=true` shows "Preview Owner / Resident app" buttons on the login screen in development only. All `EXPO_PUBLIC_*` values are bundled into the app and readable by anyone, so never put secrets there.

### E.3 Start Expo

```powershell
npx expo start          # same as: npm start
```

- **Expo Go on a phone:** install Expo Go (SDK 58 version), make sure the phone and PC are on the same Wi-Fi, scan the QR code. If the network blocks it, use `npx expo start --tunnel`.
- **Android emulator:** start an emulator in Android Studio, then press `a` in the Expo terminal.
- **Native Android dev build:** `npm run android` (= `expo run:android`). Needs the Android SDK and JDK. It generates `mobile/android/` (git-ignored) and installs a development client.
- **iOS:** needs a Mac (`npm run ios`). There is no `eas.json` in the repo yet, so EAS cloud builds are not configured.

The first request after the Render service has been idle can take ~50 seconds (free plan cold start). The app's API timeout is 30 seconds, so the very first login may time out once; try again.

### E.4 Checks

```powershell
npm run typecheck      # tsc --noEmit
npm run lint           # eslint .
npm test               # jest
npm run verify         # all three
```

Expected on commit `b2bd6e3` (run on 3 Dec 2026): typecheck clean, lint clean, **19 test suites, 163 tests passed**. Use `npm run lint`, not `npx expo lint` (the latter fails its own version check on SDK 58; see `mobile/AGENTS.md`).

---

## F. Codebase explanation

A folder-by-folder map is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). The essentials:

### F.1 Mobile (`mobile/src`)

| Area | Where | How it works |
|---|---|---|
| Entry | `index.ts` → `App.tsx` → `providers/AppProviders.tsx` | Fonts, TanStack Query client, toasts, then `RootNavigator` |
| Navigation | `navigation/RootNavigator.tsx`, `AuthNavigator.tsx`, `OwnerNavigator.tsx`, `ResidentNavigator.tsx`, `types.ts` | React Navigation (not Expo Router). Exactly one tree is mounted: Auth (signed out), Owner (owner/manager), Resident, or `UnsupportedRoleScreen` |
| Authentication | `auth/session.ts` (Zustand store: `restoring`/`signedOut`/`signedIn`/`restoreFailed`), `auth/tokenStorage.ts` (secure store), `api/services/auth.ts` | `restore()` on launch reads stored tokens and refreshes; `signIn`/`signOut` update the store; sign-out listeners clear caches |
| Role detection | `auth/authContract.ts` | The only place that parses login/refresh responses and maps role names to `AppRole`: `owner`, `manager`, `resident`, else `unknown`. Priority owner > manager > resident. accountant, caretaker and super_admin map to `unknown` |
| Capability map | `auth/capabilities.ts` | `properties.view`, `properties.manage` for owner and manager; `useCan()` hides buttons. Mirrors the backend; never grants more |
| API client | `api/client.ts` | axios with base URL from `config/env.ts`, 30 s timeout, bearer token, one shared refresh for concurrent 401s, envelope unwrapping; errors mapped in `api/errors.ts` |
| Services | `api/services/crud.ts` (generic CRUD), `resources.ts` (one per resource), `endpoints.ts` (paths) | Feature code calls services, never axios directly |
| Feature: properties | `features/properties/` | `propertyContract.ts` (parse API data), `propertyApi.ts`, `queries.ts` (TanStack Query hooks), `propertyForm.ts` (zod schema), `FormSteps.tsx`, `PhotoManager.tsx`/`photos.ts` (photos are local-only: no upload API yet), `usePropertyScope.ts` |
| Screens | `screens/auth`, `screens/owner` (dashboard, more, `properties/` list/details/form), `screens/resident` (placeholder tabs), `screens/shared` | Screens compose components and feature hooks |
| Components | `components/common` (Button, TextField, SelectField, Card, Badge, ListItem, Screen, BottomSheet, ConfirmDialog, Blocks…), `components/feedback` (state views, QueryBoundary, OfflineBanner) | Reusable UI only; no API calls |
| Theme | `theme/colors.ts` (Deep Teal + Coral + Apricot), `typography.ts`, `spacing.ts` | Use theme tokens; `theme/__tests__/palette.test.ts` checks contrast |
| Translations | `i18n/locales/en.json` (complete), `hi.json`, `gu.json` (partial, fall back to English) | All user-facing text via i18next keys |
| State | Server data: TanStack Query. Session: `auth/session.ts`. Selected property: `store/propertyContext.ts`. Dev UI preview: `dev/uiPreview.ts` | No Redux |
| Module readiness | `constants/modules.ts` | Each module's `apiStatus` (`available`/`partial`/`missing`) and what API is missing; placeholders read this |
| Tests | `**/__tests__/*.test.ts(x)`, `jest.setup.ts`, `test-utils/` (fixtures, including recorded new-backend responses) | Jest + RNTL; network mocked |

### F.2 Backend (`backend/app`)

| Area | Where | How it works |
|---|---|---|
| Entry point | `main.py` (`create_app()`) | Middleware, error handlers, health router, `/api/v1` router |
| Routers | `api/v1/router.py` mounts `modules/<name>/router.py` | Most modules use `common/crud.py`'s `build_crud_router` with a `ResourceSpec` (exact v0.1.0 paths and param names) |
| Models | `modules/<name>/models.py`, all imported in `models.py`; mixins in `common/models.py` | SQLAlchemy 2 typed models matching the existing schema (soft delete via `is_deleted`) |
| DB connection | `core/database.py`, settings in `core/config.py` | Sync engine, psycopg 3, SSL, small pool; prepared statements disabled automatically on the transaction pooler (port 6543) |
| Authentication | `modules/auth/` (`service.py`, `repository.py`, `router.py`), `core/security.py` | Argon2id (bcrypt accepted), 15-min HS256 access JWT, refresh tokens stored as SHA-256 hashes in `auth_sessions`, rotation with reuse detection |
| Authorization | `api/deps.py` (`get_principal`, `require_manager`, `require_super_admin`), `core/permissions.py` (`MANAGE_ROLES = owner, manager, admin`) | Each router declares `read_dep`, `write_dep`, `delete_dep` |
| Business isolation | `common/scoping.py` (`restrict`, `check_tenant_write`, `require_parent`) | Tenant id from the token's user, never from the body; child tables scoped through their property |
| Schemas | `modules/<name>/schemas.py`, bases in `common/schemas.py` | Pydantic request/response models; response envelope in `core/responses.py` |
| Errors | `core/exceptions.py` | 401/403/404/409/422 with the exact messages the app expects |
| Migrations | `migrations/` + `alembic.ini` | `0001` baseline (stamp only), `0002` RLS lock-down. Current version: **0002** |
| Config | `core/config.py` | pydantic-settings reading `.env` |
| Tests | `tests/conftest.py`, `tests/api/test_*.py` | 42 tests: auth, CRUD, tenant isolation, schema compatibility, transactions/errors |

### F.3 Where to add a new feature

Step-by-step checklists (backend module, migration, mobile screen, role capability) are in [docs/DEVELOPMENT_GUIDELINES.md](docs/DEVELOPMENT_GUIDELINES.md#adding-a-feature). In short: backend module + migration + tests first, update the contract/Swagger, then mobile service → feature hooks → screen → navigation, update `constants/modules.ts`, then tests.

---

## G. Database documentation

| Item | Value (verified read-only on 3 Dec 2026) |
|---|---|
| Technology | Supabase PostgreSQL 17, database `postgres`, schema `public` |
| Connection | Supabase session pooler, port 5432, `sslmode=require` |
| Tables | 13 application tables + `alembic_version` |
| Migration version | **0002** |
| RLS | Enabled on all 14 tables; `anon` and `authenticated` have no privileges |

**Tables:** `tenants`, `users`, `roles`, `permissions`, `user_roles`, `role_permissions`, `auth_sessions`, `properties`, `buildings`, `floors`, `rooms`, `beds`, `room_amenities`.

**Relationships (foreign keys):**

```
tenants ─┬─< users ─< auth_sessions
         ├─< user_roles >─ roles ─< role_permissions >─ permissions
         └─< properties ─< buildings ─< floors ─< rooms ─┬─< beds
                                                          └─< room_amenities
```

Full table/column list and access rules: [docs/API_AND_DATABASE.md](docs/API_AND_DATABASE.md) and the generated [backend/docs/database/EXISTING_SCHEMA.md](backend/docs/database/EXISTING_SCHEMA.md).

**Tenant isolation** is enforced in the backend (G above, `common/scoping.py`), not by RLS: the backend's database user bypasses RLS. RLS exists to block Supabase's auto-generated public API.

**Inspecting the database safely:** use only the read-only scripts (`check_api_exposure.py`, `inspect_db.py`, `verify_readonly.py`). They open read-only sessions and print no credentials. Do not use the Supabase SQL editor to change data.

**Future migrations:**

1. Write an Alembic migration in `backend/migrations/versions/` (naming: `YYYYMMDD_NNNN_description.py`). Never edit `0001`/`0002`.
2. Every new table **must** enable RLS and revoke all privileges from `anon` and `authenticated` in the same migration. Supabase's default privileges otherwise grant those roles TRUNCATE, TRIGGER and REFERENCES on new tables. Copy the pattern from `20261201_0002_lock_down_supabase_api_access.py`.
3. Never write destructive migrations (dropping columns/tables with data) without an explicit plan.
4. Review the SQL first: `uv run alembic upgrade head --sql`.
5. Applying it (`uv run alembic upgrade head`) changes the shared production database and **requires the owner's approval**. Afterwards run `check_api_exposure.py`.

---

## H. API documentation

| | URL | Status (3 Dec 2026) |
|---|---|---|
| New backend (staging, this repo) | https://pg-erp-api-v2.onrender.com | `/health` 200, `/health/database` 200 |
| Old backend (production, not in this repo) | https://pg-erp.onrender.com | `/health` 200 |
| Local | http://127.0.0.1:8000 | when you run uvicorn |

- **Swagger:** `<base URL>/docs`; OpenAPI JSON at `<base URL>/openapi.json`. The frozen v0.1.0 contract is `docs/openapi-v0.1.0.json`.
- **Envelope:** every response is `{ "success": bool, "message": str, "errorMessage": str | null, "data": ... }`.
- **Authentication flow:**
  1. `POST /api/v1/auth/login` `{ "email", "password" }` → `data: { access_token, refresh_token, token_type: "bearer", expires_in, user: { id, full_name, email, tenant_id, roles[] } }`
  2. Send `Authorization: Bearer <access_token>`.
  3. `POST /api/v1/auth/refresh` `{ "refresh_token" }` → new pair; the old refresh token stops working. Reusing an old refresh token revokes all of that user's sessions.
  4. `POST /api/v1/auth/logout` `{ "refresh_token" }` revokes the session.
  5. `GET /api/v1/auth/me` returns the current user, roles and business.
- **Token expiry:** access 15 minutes; refresh 30 days.
- **CRUD pattern** (every resource): `GET /api/v1/<resource>` (list; `?id=` for one), `POST /api/v1/<resource>` (create; with `id` = partial update), `DELETE /api/v1/<resource>/{id}` (soft delete; 409 if active children exist).
- **Common errors:**

| Status | `message` | When (`errorMessage` carries the detail) |
|---|---|---|
| 401 | `Authentication required.` | No token |
| 401 | `Authentication failed.` | Bad/expired token or inactive user |
| 401 | `Login failed.` | Wrong email or password, or inactive account |
| 401 | `Token refresh failed.` | Unknown, expired or reused refresh token |
| 403 | `Access denied.` | Role not allowed, or writing into another business |
| 404 | `Not found.` | Missing, deleted, or another business's record |
| 409 | `Record still in use.` | Delete blocked by active children; errorMessage e.g. `Remove its buildings first.` |
| 409 | `Conflict.` | Other conflicts, e.g. a duplicate code |
| 422 | `Request validation failed.` | Invalid body or parameters |

Messages are defined in `backend/app/core/exceptions.py`.

Full endpoint list with the role allowed for each: [docs/API_AND_DATABASE.md](docs/API_AND_DATABASE.md#endpoints). How to add an endpoint: [docs/DEVELOPMENT_GUIDELINES.md](docs/DEVELOPMENT_GUIDELINES.md#adding-a-backend-endpoint).

---

## I. Roles and permissions

Roles in the database today: `owner`, `manager`, `accountant`, `caretaker`, `super_admin`. There is **no `resident` role** in the database yet. The `permissions` table is empty; access is decided by role names in code.

| Role | Backend access (enforced) | Mobile app |
|---|---|---|
| Owner | Manage own business: properties, buildings, floors, rooms, beds, amenities, users, user-role assignments; update own business details (not create a business or change its status); read roles/permissions | Owner (management) app |
| Manager | **Same as owner** for every current endpoint (`MANAGE_ROLES`) | Same management app; a "Manager" label. Not treated as owner in code |
| Accountant | 403 on all management endpoints; may read own business, roles, permissions | "Role not supported yet" screen |
| Caretaker | Same as accountant | "Role not supported yet" screen |
| Resident | Role does not exist yet; code would give 403 on management endpoints | Resident navigator exists with placeholder screens |
| Super admin | All businesses; create/delete businesses; write roles, permissions, role-permissions | "Role not supported yet" screen (API only) |

**UI restrictions are not security.** The mobile capability map (`auth/capabilities.ts`) only hides buttons that the backend would refuse anyway. Every rule must be enforced in the backend (`api/deps.py` dependencies + `common/scoping.py`) and covered by a backend test. When adding an owner-only feature, add the backend check first, then a capability in the mobile map.

---

## J. Deployment

Details: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

| Item | Value |
|---|---|
| Repository / branch | `Deven213/pg-erp`, `main` |
| New backend service | Render `pg-erp-api-v2`, https://pg-erp-api-v2.onrender.com, Singapore, free plan, created from `render.yaml` |
| Commit running on it | `675cf4e` (deployed 3 Dec 2026). Later commits changed only tests, scripts and docs |
| Auto-deploy | **Off.** Deploys are manual from the Render dashboard |
| Migrations on deploy | **None** |
| Old backend | `pg-erp.onrender.com`, separate codebase and Render service, untouched, used by production app builds |
| Database | the single Supabase project (section G) |

**Render environment variables** (names only; values live only in Render): `ENVIRONMENT=production`, `DB_HOST`, `DB_PORT`, `DB`, `DB_USER`, `DB_PASSWORD`, `DB_SSLMODE`, `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `JWT_SECRET` (generated by Render), `ACCESS_TOKEN_MINUTES`, `REFRESH_TOKEN_DAYS`. See `render.yaml`.

**Safe deployment:** merge reviewed code to `main` → tests green locally → owner approves → "Manual Deploy → Deploy latest commit" in Render → verify:

```powershell
cd backend
uv run python scripts/verify_deployment.py https://pg-erp-api-v2.onrender.com
```

Expected: 10 checks, `RESULT: all checks passed`. The script sends no credentials and writes nothing.

**Avoid accidental production changes:** do not touch the old `pg-erp` service; do not change the production URL in the mobile app; do not run migrations or data scripts against Supabase without approval; do not enable auto-deploy without agreement.

---

## K. Testing guide

| Suite | Command | Last verified result | Verified how |
|---|---|---|---|
| Backend unit/API tests | `uv run pytest` (in `backend/`) | **42 passed** | Run on 3 Dec 2026 at `b2bd6e3` |
| Backend lint/format | `uv run ruff check app tests scripts` + `ruff format --check` | All checks passed; 108 files formatted | Run on 3 Dec 2026 |
| Contract | `uv run python scripts/compare_contract.py` | 40 operations, 0 differences, 2 additive | Run on 3 Dec 2026 |
| Database exposure | `uv run python scripts/check_api_exposure.py` | 0 tables without RLS, version 0002 | Run on 3 Dec 2026 (read-only) |
| Mobile typecheck / lint / tests | `npm run verify` (in `mobile/`) | tsc clean, eslint clean, 19 suites / 163 tests passed | Run on 3 Dec 2026 at `b2bd6e3` |
| Deployment verification | `scripts/verify_deployment.py <url>` | 10/10 | Historical: recorded at `21556dc`/`a7cb28b` (3 Dec 2026). Health endpoints re-checked today |
| Rolled-back write test | `scripts/write_test_rollback.py` | 19/19, all changes rolled back | Historical: recorded at `3b49052`. Not re-run (writes to the database) |
| Live end-to-end | `scripts/e2e_live.py` | 57/57 against pg-erp-api-v2 | Historical: recorded at `f683b72`. Not re-run (writes test records) |

Rules: report only results you ran or can point to; say "historical" with the commit otherwise. Never run database-writing suites without the owner's approval. Add tests with every change (backend: `tests/api/`; mobile: `__tests__/` next to the code).

---

## L. Known limitations and pending work

Only what is verified in the code (`mobile/src/constants/modules.ts` lists each module's missing API):

- **Residents:** no resident role in the database, no resident/guardian/KYC endpoints. Resident app screens are placeholders.
- **Rent and payments, deposits, expenses:** no invoice, payment, deposit or expense endpoints or tables.
- **Complaints, notices, notifications:** no endpoints or tables.
- **Reports and dashboard figures:** no summary/report endpoints; dashboard needs occupancy/rent/expense summaries.
- **Property photos:** picked and shown on the device only; no upload/storage API (`docs/PROPERTY_PHOTOS_BACKEND.md` has the proposal). Property contact, amenities, documents and rules fields are not in the API.
- **Super admin:** API only; no mobile screens.
- **Accountant and caretaker:** no permission matrix agreed; app shows "not supported".
- **Staff:** logins via `/users` + `/user-roles` only; no attendance, shifts, leave or salary.
- **Settings:** no change-password or preferences endpoints.
- **Environment:** no separate development database; no EAS build configuration (`eas.json`); Render free plan cold starts (~50 s).
- **Test data:** labelled `ZZ DEV TEST` records (2 businesses, 4 users and related rows) are still in the database. A cleanup plan exists (`scripts/dev_test_accounts.py plan`) but has **not** been approved or run.
- **Translations:** Hindi and Gujarati are partial.
- **Old backend:** production still uses a codebase outside this repo; switching production to the new backend is a future, approval-gated step.

---

## M. Troubleshooting

| Problem | Fix |
|---|---|
| `npm ci` fails with peer/version errors | Use the Node LTS supported by Expo SDK 58; delete `node_modules` and retry; never mix `npm install <pkg>` for Expo packages, use `npx expo install` |
| Wrong package versions warning | `npx expo install --fix`, then `npx expo-doctor` |
| Python version errors | `uv python install 3.12` then `uv sync --python 3.12`; the project rejects 3.14+ |
| `.venv\Scripts\python.exe` blocked ("Application Control") | Windows policy issue seen on the original PC. Use `scripts/run.ps1` there, or ask your admin to allow it |
| Expo Go shows a blue/red error screen | Expo Go must be the SDK 58 version; reload with `r`; clear the bundler cache with `npx expo start -c` |
| Phone can't connect to Metro | Same Wi-Fi as the PC, allow Node through the firewall, or `npx expo start --tunnel` |
| App can't reach a local backend | Use your LAN IP (or `10.0.2.2` on the emulator), run uvicorn with `--host 0.0.0.0`, allow port 8000 in the firewall |
| `npm run android` fails | Install Android Studio, SDK and a JDK; set `ANDROID_HOME`; accept SDK licences; check `adb devices` |
| Port 8000 or 8081 in use | Use `--port 8001` for uvicorn / `npx expo start --port 8082`, or stop the other process |
| `/health/database` fails or tests of the DB connection fail | Check `backend/.env` values, use the session pooler host on port 5432 with `DB_SSLMODE=require`; too many connections → lower pool sizes |
| Login returns `Login failed.` | Wrong email/password, or the account is inactive; ask the owner |
| App signs you out repeatedly | Refresh token expired or reused (another device rotated it); sign in again |
| First request times out | Render free plan cold start (~50 s); wait and retry; check `/health` in a browser |
| Low disk space on Windows | Point caches to a larger drive: set `npm_config_cache`, `UV_CACHE_DIR` and `TMP`/`TEMP` to folders on that drive; Gradle cache (`%USERPROFILE%\.gradle\caches`) can be large |

---

## N. First-day checklist

1. Get GitHub collaborator access and clone `Deven213/pg-erp`.
2. Install Git, Node LTS, Python 3.12, uv, and Expo Go on your phone (Android Studio optional).
3. `cd backend; uv sync --python 3.12; uv run pytest` → 42 passed.
4. `cd mobile; npm ci; npm run verify` → 163 tests passed.
5. Create `mobile/.env.development.local` pointing at `https://pg-erp-api-v2.onrender.com` (E.2).
6. Open https://pg-erp-api-v2.onrender.com/health and `/docs` in a browser.
7. `npx expo start`, open in Expo Go, and sign in with the dev test account the owner shared with you (C.4).
8. Read sections B, F and I of this document and [docs/DEVELOPMENT_GUIDELINES.md](docs/DEVELOPMENT_GUIDELINES.md).
9. If you will run the backend against the database: receive DB credentials securely, fill `backend/.env`, run `scripts/check_api_exposure.py` (read-only).
10. Create a branch for your first task (`git switch -c feature/<name>`) and agree the task with the owner before changing the database or deployments.

---

## O. Development rules

1. **Never mix PG ERP with other projects** (for example Nexchool): separate repositories, databases, credentials, Render services and test data.
2. **Never commit secrets:** `.env` files, passwords, tokens, DB credentials, test-account files. Only `.env.example` with placeholders is committed. Check `git status` and `git diff --staged` before every commit.
3. **Never use production data for experiments.** The single database is production. Use the in-memory test database and the labelled dev test accounts.
4. **Never switch production API URLs** (mobile `.env`, `DEFAULT_API_BASE_URL`, old Render service) **without approval.**
5. **Verify API contracts:** never invent endpoints or fields. Check Swagger / `docs/openapi-v0.1.0.json`; run `compare_contract.py` after backend changes.
6. **Respect permissions and tenant isolation:** every query through `common/scoping.py`; every endpoint with an explicit role dependency; tests for 403 and cross-business 404.
7. **Write tests for every change** and run `uv run pytest` / `npm run verify` before pushing.
8. **Use branches and meaningful commits** (`feature/...`, `fix/...`; messages like `backend: add complaints module`). Open a pull request into `main`.
9. **Do not delete or modify database data, run migrations, or deploy without the owner's approval.**
10. **Ask the owner** whenever a change touches the database, deployments, credentials or production.

More: [docs/DEVELOPMENT_GUIDELINES.md](docs/DEVELOPMENT_GUIDELINES.md).
