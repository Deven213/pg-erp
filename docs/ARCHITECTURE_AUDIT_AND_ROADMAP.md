# PG ERP: Architecture Audit, Gap Analysis and Roadmap

**Date:** 1 Dec 2026 · **Type:** first-task audit (no code, schema or data changed)
**Inspected:** `E:\pg` (mobile, docs, prototype, wireframes), the live API at https://pg-erp.onrender.com, and the OpenAPI spec.
**Not inspected (not available):** the backend source code and the database. See §1.

---

## 1. What exists today (verified)

| Area | Status | Evidence |
|---|---|---|
| `E:\pg\mobile` | **Present.** Expo SDK 58, React Native, TypeScript. About 6,400 lines of source and 17 test files (137 tests passing at the last run) | Inspected |
| `E:\pg\backend` | **Not present.** No PG ERP backend anywhere on E: or in the user folders on C: | Searched 1 Dec 2026 |
| `E:\pg\database` | **Not present.** No migrations, schema files or SQL | Searched |
| Database settings | **None in the workspace.** No `DB_*`, `DATABASE_URL` or Supabase variables for PG ERP | Searched (variable names only) |
| Live backend | **Running.** `GET /health` → 200; uvicorn behind Render and Cloudflare, which points to FastAPI | Read-only requests |
| Live OpenAPI | **Identical** to `docs/openapi-v0.1.0.json` (v0.1.0, 40 operations) | Byte comparison, 1 Dec 2026 |
| Database behind the live API | **Unknown.** Nothing returns data without a token, and no working test account exists | `docs/API_FRONTEND_INTEGRATION_AUDIT.md` |
| Git | One commit (`fd00006`) on `main`, pushed to the public repo `Deven213/pg-erp`. **46 changed files are not committed** (teal theme, property photos, step-by-step property form) | `git status` |

**Consequence:** phases 2 and 4 of the requested plan (backend and database analysis, database connection) **cannot start** until the backend repository is available. Everything below about the backend and database is either read from the live spec or a **proposal**, and is labelled that way.

---

## 2. Mobile frontend: current architecture (verified)

```
src/
  api/          client.ts (axios, Bearer token, single shared refresh, envelope check, ApiError)
                endpoints.ts (all 40 documented paths) · services/ (auth, crud factory, 12 resources) · types/ (request types match spec 14/14)
  auth/         session.ts (zustand), tokenStorage.ts (SecureStore), authContract.ts (token, role and tenant parsing; unverified)
  components/   common/ (17 shared UI parts), feedback/ (loading, empty, error, query boundary), property/ (switcher)
  features/     properties/ (contract, api, queries, form, photos, steps, preview store), inventory/ (occupancy counts)
  navigation/   Root → Auth | Owner (5 tabs and a stack) | Resident (5 tabs), never mounted together
  screens/      auth/, owner/ (dashboard, properties list, details, 4-step form), resident/ (placeholders), shared/
  store/ theme/ (Deep Teal palette, contrast tested) i18n/ (en; hi and gu partial) utils/ dev/ (development-only Preview mode)
```

**Strengths to keep:**
- Typed request contracts that match the spec.
- Centralised error handling.
- Separate navigation trees per role.
- Server state through TanStack Query.
- An approved design system.
- Honest placeholders instead of fake data.

**Differences from the target structure in prompt §6** (non-blocking; adopt gradually, module by module):

| Target | Current | Recommendation |
|---|---|---|
| `screens/owner/<module>/` | Only `properties/` exists; other modules use one placeholder screen | Create a folder per module when that module is built |
| `api/client`, `api/endpoints` as folders | Single files | Keep as is. Small and clear; split only if they grow |
| `features/<module>` holding the API, queries, contract and form | Used for properties | **Make this the standard pattern** for every module (screens stay thin) |
| `hooks/`, `types/` | Mostly empty | Use for genuinely shared code only |

---

## 3. API: current contract (verified from the live spec)

- **40 operations:**
  - auth: login, refresh, logout;
  - list (with optional `?id=`), save and delete for each of tenants, users, roles, permissions, user-roles, role-permissions, properties, buildings, floors, rooms, beds and room-amenities;
  - `GET /health`.
- **Every response** uses the envelope `{ success, message, errorMessage, data }`, with `data` of **any** shape (not documented).
- **Updating a record:** `POST` with an `id`; there's no PUT or PATCH.
- **Querying:** the only query parameter is `?id=`. There's no pagination, filtering, search or parent filter.
- **Auth:** Bearer JWT on all 36 resource operations.
- **Frontend use:** 10 of 40 operations are used by screens; 30 have service code but no screen (full table in `mobile/docs/API_FRONTEND_INTEGRATION_AUDIT.md`).

**Modules in the requested scope with no API at all:**
- residents, KYC, guardians;
- reservations and bed allocations;
- rent setup, invoices, payments, deposits;
- expenses, vendors;
- complaints and maintenance;
- staff and attendance;
- reports and dashboard summaries;
- notifications;
- subscriptions;
- visitors;
- audit logs;
- file uploads;
- every resident-scoped endpoint.

---

## 4. Database: what can be inferred (not verified)

The request schemas imply these tables and parent links: `tenants`, `users`, `roles`, `permissions`, `user_roles(user_id, role_id, tenant_id)`, `role_permissions`, `properties(tenant_id)` → `buildings(property_id)` → `floors(building_id)` → `rooms(floor_id)` → `beds(room_id, status ∈ available|occupied|reserved|maintenance|inactive)`, and `room_amenities(room_id)`.

**Can't be determined without database access:**
- actual columns and types;
- constraints, indexes and foreign keys;
- whether Supabase is the database in use;
- row counts, and whether any of the data is production data;
- migration history;
- whether tenant isolation is enforced (by the API code, by Row Level Security, or not at all).

---

## 5. Gap analysis

### 5.1 Blockers (nothing in the backend or database can progress until these are resolved)

| # | Gap | Impact | Needed from you |
|---|---|---|---|
| B1 | **Backend source code not available** | Can't inspect the framework or ORM, add endpoints, write migrations or run backend tests | GitHub URL, or a copy at `E:\pg\backend` |
| B2 | **No database access** | Can't read the schema, confirm Supabase, or plan migrations | A newly rotated password in a local backend `.env` (never in chat); host, port, database and user names |
| B3 | **No working test login** | Every response shape, role name and the `tenant_id` source is unverified | A test Owner account (and later a test Resident) |
| B4 | **Tenant isolation unknown** | Could expose one business's data to another, a **critical** risk | Answered by B1 and B2: review the auth dependency and query scoping |

### 5.2 Contract gaps in the existing API (to fix in the backend once B1 is resolved)

1. **Response models aren't declared.** Swagger types every `data` as `any`, so the frontend can't be type-checked against it. Add Pydantic response models.
2. **No parent filters, pagination or search** (e.g. `?property_id=`, `page`, `page_size`, `q`). The dashboard currently downloads every building, floor, room and bed.
3. **Login response undocumented:** token fields, role, and `tenant_id`.
4. **Update semantics undocumented:** whether POST-with-id replaces or merges the record.
5. **Delete behaviour undocumented:** whether deleting a property cascades to buildings and beds, or is refused when residents are present.
6. **Status values undocumented** for property, building, room and tenant, except beds.
7. **The health check doesn't check the database.**
8. **No current-user endpoint** (`/auth/me`), so the app has to guess the role and business from the token.

### 5.3 Feature gaps (frontend and backend both missing)

These are the requested phases 8–19, none of which have an API. Each needs a schema design, endpoints, a migration and screens. They are **not started**, and that is correct, because backend access is a prerequisite.

### 5.4 Housekeeping

- 46 uncommitted files in `E:\pg`. Commit them before backend work begins.
- `share/pg-erp-wireframe.zip` duplicates `share/pg-erp-wireframe/`.
- Hindi and Gujarati translations are incomplete for the newer screens.

---

## 6. Proposed target architecture (proposal: to confirm against the real backend)

```
React Native (Expo, TS) ── HTTPS/JSON /api/v1 ──▶ FastAPI
                                                   ├─ api/v1/router.py (includes each module's router)
                                                   ├─ core/ config · database (async SQLAlchemy engine, pooler) · security (JWT, hashing)
                                                   │        deps: current_user → current_tenant (scope for every query) · exceptions → envelope
                                                   ├─ modules/<name>/ router · schemas (Pydantic in/out) · service · repository · models
                                                   └─ migrations/ (Alembic, version-controlled, reviewed SQL)
                                                                     ▼
                                                   Supabase PostgreSQL (session pooler, SSL required)
```

**Key decisions to confirm once the backend code is visible:**
1. **Keep the existing FastAPI app.** Restructure it into `modules/` step by step, without rewriting it or changing the current 40-endpoint contract.
2. **Enforce tenant isolation on the server, in two layers:**
   - every repository query filters by the `tenant_id` taken from the token (never from the request body);
   - optionally, Supabase Row Level Security as a second layer.
   Cross-tenant tests are mandatory.
3. **Response envelope stays** `{success, message, errorMessage, data}`. Add typed `data` models, and add pagination as `data: { items, page, page_size, total }` **only for new endpoints**, or after your approval for existing ones.
4. **Additive API changes only.** New query parameters (`property_id`, `page`) are optional, so the current app keeps working.
5. **Database:** UUID primary keys, `tenant_id` on every business table, foreign keys with deliberate on-delete rules, `created_at`/`updated_at`, append-only financial and deposit ledgers, audit logs. No destructive migrations without approval.
6. **Supabase connection:** a long-running FastAPI server on Render uses the **session pooler** (port 5432) with `sslmode=require` and a small pool (e.g. 5 + 5 overflow). Credentials only in backend environment variables (`DB_HOST`, `DB_PORT`, `DB`, `DB_USER`, `DB_PASSWORD`); the mobile app never connects to the database.
7. **Frontend:** keep the current structure; every new module follows the `features/<module>` + `screens/owner/<module>` pattern used for properties.

---

## 7. Roadmap (re-sequenced around the blockers)

| Step | Work | Depends on | Status |
|---|---|---|---|
| 0 | Commit the 46 pending mobile changes | Your approval | Pending |
| 1 | Project and architecture inspection (this document) | — | **Done** (backend parts blocked) |
| 2 | Backend code review: framework, ORM, structure, auth, tenant scoping; full endpoint → table map | B1 | Blocked |
| 3 | Database connection (env-based, pooler, SSL), **read-only** schema and data inventory, schema-vs-API comparison | B1, B2 | Blocked |
| 4 | Real-response check with a test Owner: fix `authContract` and `propertyContract`; confirm role names and `tenant_id` | B3 | Blocked |
| 5 | Backend foundation: response models, `/auth/me`, tenant dependency, database health check, test setup, Alembic baseline of the existing schema (no changes) | 2, 3 | Planned |
| 6 | Cross-tenant and permission test suite against the existing endpoints | 5 | Planned |
| 7 | Property module closure: filters and pagination (additive), delete rules | 5, 6 | Planned |
| 8 | Buildings, floors, rooms and beds: full vertical slice (screens to database) | 7 | Planned |
| 9+ | Residents/KYC → reservations and allocations → invoices and payments → deposits → expenses → complaints and maintenance → staff → reports → notifications → subscriptions → Resident app → Super Admin → QA and release, each as a vertical slice with migrations and tests | Previous step | Planned |

The documentation set in prompt §17 will be created **as each item becomes true**, starting with `SYSTEM_ARCHITECTURE`, `API_CATALOGUE` and `MULTI_TENANT_DESIGN` at step 2, so no proposal is documented as implemented.

---

## 8. Decisions needed from you

1. **Backend repository:** its location or GitHub URL (unblocks steps 2 and 3).
2. **Database access:** the rotated password in a local backend `.env` (step 3).
3. **Test Owner account** (step 4).
4. **Commit the 46 pending mobile changes now?** (step 0)
5. **Is the GitHub repo `Deven213/pg-erp` staying public?** Once the backend and database settings live alongside it, a private repo is strongly recommended.
