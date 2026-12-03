# PG ERP — API and Database Reference

Verified against the code at commit `b2bd6e3` (3 Dec 2026). Overview and auth flow: [PG_ERP_DEVELOPER_HANDOVER.md, section H](../PG_ERP_DEVELOPER_HANDOVER.md#h-api-documentation).

## Base URLs

| Environment | URL | Notes |
|---|---|---|
| New backend (staging) | https://pg-erp-api-v2.onrender.com | This repository. Swagger at `/docs` |
| Old backend (production) | https://pg-erp.onrender.com | Different codebase, not in this repository |
| Local | http://127.0.0.1:8000 | `uv run uvicorn app.main:app --reload` |

Frozen contract: [`openapi-v0.1.0.json`](openapi-v0.1.0.json) (40 operations). The new backend matches it (`backend/scripts/compare_contract.py`: 0 differences) and adds 2 endpoints. **Contract v0.2** (decision D9, Phase A): [`openapi-v0.2.0.json`](openapi-v0.2.0.json) adds optional parent filters to 4 list operations; nothing else changes, so v0.1.0 clients keep working.

## Endpoints

Access rules come from each router's `read_dep` / `write_dep` / `delete_dep` (`backend/app/modules/<name>/router.py`) and `backend/app/api/deps.py`:

- **Signed in:** any active user with a valid access token (`get_principal`).
- **Manager roles:** `owner`, `manager` (and the `admin` alias, not present in the database) or `super_admin` (`require_manager`).
- **Super admin:** `super_admin` only (`require_super_admin`).

All reads and writes are limited to the caller's business except for `super_admin` (`backend/app/common/scoping.py`).

| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `/health` | Public | v0.1.0 |
| GET | `/health/database` | Public | **Additive.** `data: {"database": "ok"}` |
| POST | `/api/v1/auth/login` | Public | `{email, password}` → tokens + user |
| POST | `/api/v1/auth/refresh` | Public (refresh token) | Rotates the refresh token |
| POST | `/api/v1/auth/logout` | Public (refresh token) | Revokes the session |
| GET | `/api/v1/auth/me` | Signed in | **Additive.** Current user, roles, business |
| GET | `/api/v1/tenants` | Signed in | Own business (super admin: all) |
| POST | `/api/v1/tenants` | Manager roles | Update own business. Creating a business or changing `status`: super admin only |
| DELETE | `/api/v1/tenants/{tenant_id}` | Super admin | |
| GET, POST | `/api/v1/users` | Manager roles | Own business's users; passwords never returned |
| DELETE | `/api/v1/users/{user_id}` | Manager roles | |
| GET | `/api/v1/roles` | Signed in | |
| POST | `/api/v1/roles` | Super admin | |
| DELETE | `/api/v1/roles/{role_id}` | Super admin | |
| GET | `/api/v1/permissions` | Signed in | Table is empty today |
| POST | `/api/v1/permissions` | Super admin | |
| DELETE | `/api/v1/permissions/{permission_id}` | Super admin | |
| GET | `/api/v1/role-permissions` | Signed in | |
| POST | `/api/v1/role-permissions` | Super admin | |
| DELETE | `/api/v1/role-permissions/{record_id}` | Super admin | |
| GET, POST | `/api/v1/user-roles` | Manager roles | |
| DELETE | `/api/v1/user-roles/{record_id}` | Manager roles | |
| GET, POST | `/api/v1/properties` | Manager roles | |
| DELETE | `/api/v1/properties/{record_id}` | Manager roles | 409 while it has active buildings |
| GET, POST | `/api/v1/buildings` | Manager roles | Scoped through the property. v0.2 filter: `property_id` |
| DELETE | `/api/v1/buildings/{record_id}` | Manager roles | |
| GET, POST | `/api/v1/floors` | Manager roles | v0.2 filters: `building_id`, `property_id` |
| DELETE | `/api/v1/floors/{record_id}` | Manager roles | |
| GET, POST | `/api/v1/rooms` | Manager roles | v0.2 filters: `floor_id`, `building_id`, `property_id`. Capacity rules below |
| DELETE | `/api/v1/rooms/{record_id}` | Manager roles | |
| GET, POST | `/api/v1/beds` | Manager roles | v0.2 filters: `room_id`, `floor_id`, `building_id`, `property_id`. Capacity rules below |
| DELETE | `/api/v1/beds/{record_id}` | Manager roles | 409 while the bed is occupied |
| GET, POST | `/api/v1/room-amenities` | Manager roles | |
| DELETE | `/api/v1/room-amenities/{record_id}` | Manager roles | |

**CRUD semantics** (`backend/app/common/crud.py`): `GET` lists (`?id=` returns one record); `POST` without `id` creates, with `id` updates only the fields sent; `DELETE` sets `is_deleted = true` (soft delete). Deleted rows and children of deleted parents are never returned. Unique codes are reusable after a delete (partial unique indexes on active rows).

**Parent filters (v0.2):** optional UUID query parameters on the structure list endpoints, combinable (AND). A parent of another business returns an empty list; an invalid UUID returns 422. Without filters the lists behave exactly as in v0.1.0.

**Room capacity and occupied beds (decisions D1, D2; `backend/app/modules/rooms/service.py`, `beds/service.py`).** Enforced in the new backend only, not in the database, so the old backend is unaffected:

| Action | Rejected when | Status, `message` |
|---|---|---|
| Add a bed, or move a bed to another room | The room already has `capacity` non-deleted beds (room row locked during the check) | 409 `Room is full.` |
| Change a room's `capacity` | Any bed in the room is `occupied` | 409 `Room is in use.` |
| Change a room's `capacity` | New capacity is below the room's bed count | 409 `Capacity is too low.` |
| Delete or move a bed | The bed is `occupied` | 409 `Bed is occupied.` |

Rent is per bed (`beds.monthly_rent`); the room's `monthly_rent` is only the default the app fills in for new beds, and changing it never changes existing beds. Until resident allocations exist, bed status `occupied` stands for an active resident.

**Envelope:** `{ "success", "message", "errorMessage", "data" }`. Error messages: [handover, section H](../PG_ERP_DEVELOPER_HANDOVER.md#h-api-documentation).

## Database

Supabase PostgreSQL 17, database `postgres`, schema `public`. Alembic version **0002** (checked read-only on 3 Dec 2026 with `scripts/check_api_exposure.py`). Column types, defaults and constraints: [`backend/docs/database/EXISTING_SCHEMA.md`](../backend/docs/database/EXISTING_SCHEMA.md) (generated read-only; its row counts are from 2 Dec 2026 and are out of date).

| Table | Columns | Belongs to |
|---|---|---|
| `tenants` | id, business_name, owner_name, email, phone, address, city, state, status, is_deleted, created_at, updated_at | — (one row per PG business) |
| `users` | id, tenant_id, full_name, email, mobile_number, password_hash, profile_image, is_active, is_verified, last_login_at, created_at, updated_at, is_deleted | tenants |
| `roles` | id, name, description, created_at, is_deleted | — (owner, manager, accountant, caretaker, super_admin) |
| `permissions` | id, permission_key, module, description, created_at, is_deleted | — (empty) |
| `user_roles` | id, user_id, role_id, tenant_id, created_at, is_deleted | users (+ same tenant), roles, tenants |
| `role_permissions` | id, role_id, permission_id, is_deleted | roles, permissions |
| `auth_sessions` | id, user_id, refresh_token_hash, device_info, ip_address, expires_at, revoked_at, created_at, is_deleted | users |
| `properties` | id, tenant_id, property_name, property_code, address, city, state, pincode, property_type, description, image_url, status, is_deleted, created_at, updated_at | tenants |
| `buildings` | id, property_id, building_name, building_code, total_floors, description, status, is_deleted, created_at | properties |
| `floors` | id, building_id, floor_number, floor_name, total_rooms, is_deleted, created_at | buildings |
| `rooms` | id, floor_id, room_number, room_type, capacity, monthly_rent, description, status, is_deleted, created_at, updated_at | floors |
| `beds` | id, room_id, bed_number, bed_type, monthly_rent, status, is_deleted, created_at, updated_at | rooms |
| `room_amenities` | id, room_id, amenity_name, description, is_deleted, created_at | rooms |
| `alembic_version` | version_num | — |

```
tenants ─┬─< users ─< auth_sessions
         ├─< user_roles >─ roles ─< role_permissions >─ permissions
         └─< properties ─< buildings ─< floors ─< rooms ─┬─< beds
                                                          └─< room_amenities
```

**Security:** RLS is enabled on all 14 tables and `anon`/`authenticated` have no privileges (migration `0002`). The backend's database user bypasses RLS; tenant isolation is enforced in the backend code. Every new table needs the same RLS + revoke in its migration (see [DEVELOPMENT_GUIDELINES.md](DEVELOPMENT_GUIDELINES.md#adding-a-database-table)).

**Data warning:** this single database serves production (old backend) and staging (new backend). It also contains labelled development test data (`ZZ DEV TEST – Business A/B`, `devtest.*@example.com` users and their properties/structure/sessions) that has not been cleaned up yet.
