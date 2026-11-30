# PG ERP: Swagger API vs Frontend Integration Audit

**Date:** 29 Nov 2026 · **Mode:** read-only (no source, config or backend data changed)
**API:** https://pg-erp.onrender.com/openapi.json (OpenAPI 3.1, "PG ERP API" v0.1.0)
**Frontend:** `E:\pg\mobile` (Expo SDK 58, React Native, TanStack Query, axios)

## How this was checked

- **Spec comparison.** The live `/openapi.json` was fetched and compared byte-for-byte with `E:\pg\docs\openapi-v0.1.0.json`: **identical**. `/docs` (Swagger UI) returns 200.
- **Request shapes.** Every request schema was compared field by field (name and required/optional) with `src/api/types/models.ts`.
- **Callers.** Every service function was traced to the screens and hooks that call it (tests excluded).
- **Runtime checks, all read-only and without credentials:**
  - `GET /health` → 200.
  - `GET /api/v1/properties`, `/beds`, `/users` → 401 "A valid Bearer access token is required."
  - Earlier phases captured the real error bodies of refresh/logout (401) and login with an unknown account (401).
- **Not runtime-verified:** any successful (200) response. There is **no working test account**, so no data endpoint could be called with a valid token. Every "CONNECTED" or "PARTIALLY CONNECTED" status below comes from **reading the code** unless stated otherwise.

## A. API Summary

| Metric | Count |
|---|---|
| Documented operations (method + path) | **40**: 3 auth, 36 resource CRUD (12 resources × list/get · save · delete), 1 health |
| CONNECTED (correct and used; static check) | **2** |
| PARTIALLY CONNECTED | **8** |
| NOT CONNECTED (no frontend code at all) | **0** |
| IMPLEMENTED BUT UNUSED | **30** |
| BLOCKED BY BACKEND (operation-level) | 0. Backend gaps block *features*, not documented operations (see F) |
| MOCK / LOCAL-ONLY workflows | 4 (see section D, item 9) |

Every documented operation has a typed service function. Only **10 of 40** are called by a screen or workflow.

**Spec facts that shape everything below:**
- **Response bodies are undocumented.** Every 200 response is `ApiResponse { success, message, errorMessage, data: any }`, so the shape of `data` is unknown.
- **The only query parameter is `?id=`.** There's no pagination, search, sort, or parent filter (e.g. `property_id`).
- **Update has no separate endpoint.** It's `POST` with an `id` in the body.
- **Auth.** Bearer JWT is required on all 36 resource operations. Auth and `/health` are public.
- **Enums.** Only `BedUpsert.status` has a fixed set of values (`available | occupied | reserved | maintenance | inactive`).

## B. Complete API Mapping

Service files: `src/api/services/auth.ts` (auth, health), `src/api/services/resources.ts` (all resources) built on `crud.ts`. Every resource service exposes `list()` → `GET /x`, `getById(id)` → `GET /x?id=`, `save(body)` → `POST /x` and `remove(id)` → `DELETE /x/{id}`. The paths in `src/api/endpoints.ts` match the spec exactly.

| # | Module | Method | Endpoint | Frontend Service | Screen/Workflow | Status | Issue |
|---|---|---|---|---|---|---|---|
| 1 | Auth | POST | `/api/v1/auth/login` | `authService.login` | LoginScreen → `useSession.login` (`src/auth/session.ts`) | PARTIALLY CONNECTED | Request `{email,password}` matches. The **login response is undocumented**: the app assumes `data.access_token` / `data.refresh_token`, a role in the body or JWT claims, and `tenant_id` (`src/auth/authContract.ts`). Only the 401 path has been seen live; no successful login yet. |
| 2 | Auth | POST | `/api/v1/auth/refresh` | `authService.refresh` | Session restore on app start; refresh-and-retry once on a 401 (`src/api/client.ts`); early refresh before JWT `exp` | PARTIALLY CONNECTED | Request `{refresh_token}` matches. The 401 rejection is verified live; the success response is unverified (same assumptions as login). |
| 3 | Auth | POST | `/api/v1/auth/logout` | `authService.logout` | More → Log out (`session.logout`) | CONNECTED | Request matches. The response isn't needed. The "already revoked" 401 is verified live. The local session is always cleared, even offline. |
| 4 | Tenants | GET | `/api/v1/tenants` (`?id=`) | `tenantsService.list/getById` | — | IMPLEMENTED BUT UNUSED | Planned for the business profile (Settings); no screen yet. |
| 5 | Tenants | POST | `/api/v1/tenants` | `tenantsService.save` | — | IMPLEMENTED BUT UNUSED | Same as #4. |
| 6 | Tenants | DELETE | `/api/v1/tenants/{tenant_id}` | `tenantsService.remove` | — | IMPLEMENTED BUT UNUSED | Platform-admin action; not appropriate for Owner/Resident apps. |
| 7 | Users | GET | `/api/v1/users` (`?id=`) | `usersService.list/getById` | — | IMPLEMENTED BUT UNUSED | Owner profile and staff logins not built. |
| 8 | Users | POST | `/api/v1/users` | `usersService.save` | — | IMPLEMENTED BUT UNUSED | Same as #7. |
| 9 | Users | DELETE | `/api/v1/users/{user_id}` | `usersService.remove` | — | IMPLEMENTED BUT UNUSED | Same as #7. |
| 10 | Roles | GET | `/api/v1/roles` (`?id=`) | `rolesService.list/getById` | — | IMPLEMENTED BUT UNUSED | Super-admin resource. The **real role names are unknown**; the app maps only `owner` and `resident` (`ROLE_NAME_MAP`). |
| 11 | Roles | POST | `/api/v1/roles` | `rolesService.save` | — | IMPLEMENTED BUT UNUSED | Super-admin only. |
| 12 | Roles | DELETE | `/api/v1/roles/{role_id}` | `rolesService.remove` | — | IMPLEMENTED BUT UNUSED | Super-admin only. |
| 13 | Permissions | GET | `/api/v1/permissions` (`?id=`) | `permissionsService.list/getById` | — | IMPLEMENTED BUT UNUSED | Super-admin only. |
| 14 | Permissions | POST | `/api/v1/permissions` | `permissionsService.save` | — | IMPLEMENTED BUT UNUSED | Super-admin only. |
| 15 | Permissions | DELETE | `/api/v1/permissions/{permission_id}` | `permissionsService.remove` | — | IMPLEMENTED BUT UNUSED | Super-admin only. |
| 16 | Properties | GET | `/api/v1/properties` (list and `?id=`) | `propertiesService.list/getById` via `propertyApi` + `usePropertiesQuery` / `usePropertyQuery` | Properties list, Property Details, Edit prefill, property switcher, Owner dashboard | PARTIALLY CONNECTED | Correct method, URL and `?id=`. **The response shape is assumed**: an array of records with PropertyUpsert field names, and `?id=` returning an object or a 1-item list (`propertyContract.ts`). A different shape shows a "couldn't read the server's response" error instead of guessing. **Tenant isolation is server-dependent** (no filter exists). Loading, empty and error states are handled. |
| 17 | Properties | POST | `/api/v1/properties` | `propertiesService.save` via `useSaveProperty` | Add Property and Edit Property (4-step form) | PARTIALLY CONNECTED | Payload matches PropertyUpsert (all 12 fields). **`tenant_id` source is unverified**: taken from the login response or JWT, else from existing properties. An owner with zero properties is blocked if login doesn't return it. Edit sends the full record (it's undocumented whether POST-with-id does a partial update). The response isn't read; lists are refetched after saving. |
| 18 | Properties | DELETE | `/api/v1/properties/{record_id}` | `propertiesService.remove` via `useDeleteProperty` | Property Details → Delete (with confirmation) | CONNECTED | Correct method and path. It refreshes the list, inventory and selected property. **Cascade to buildings, rooms and beds is undocumented.** |
| 19 | Buildings | GET | `/api/v1/buildings` (`?id=`) | `buildingsService.list` | `fetchInventory` → dashboard counts, property cards, details, form review | PARTIALLY CONNECTED | Used **only for counts**. The response is assumed to be an array with `id` and `property_id`. It fetches **all** buildings with no filter and groups them on the phone. `?id=` isn't used. No building screens exist. |
| 20 | Buildings | POST | `/api/v1/buildings` | `buildingsService.save` | — | IMPLEMENTED BUT UNUSED | Building management not built (next phase). |
| 21 | Buildings | DELETE | `/api/v1/buildings/{record_id}` | `buildingsService.remove` | — | IMPLEMENTED BUT UNUSED | Same as #20. |
| 22 | Floors | GET | `/api/v1/floors` (`?id=`) | `floorsService.list` | `fetchInventory` (counts) | PARTIALLY CONNECTED | Counts only. Assumes `id` and `building_id`. Fetches all floors. |
| 23 | Floors | POST | `/api/v1/floors` | `floorsService.save` | — | IMPLEMENTED BUT UNUSED | Not built. |
| 24 | Floors | DELETE | `/api/v1/floors/{record_id}` | `floorsService.remove` | — | IMPLEMENTED BUT UNUSED | Not built. |
| 25 | Rooms | GET | `/api/v1/rooms` (`?id=`) | `roomsService.list` | `fetchInventory` (counts) | PARTIALLY CONNECTED | Counts only. Assumes `id` and `floor_id`. Fetches all rooms. |
| 26 | Rooms | POST | `/api/v1/rooms` | `roomsService.save` | — | IMPLEMENTED BUT UNUSED | Not built. |
| 27 | Rooms | DELETE | `/api/v1/rooms/{record_id}` | `roomsService.remove` | — | IMPLEMENTED BUT UNUSED | Not built. |
| 28 | Beds | GET | `/api/v1/beds` (`?id=`) | `bedsService.list` | `fetchInventory` → occupancy, vacant beds, alerts | PARTIALLY CONNECTED | Counts only. Assumes `id`, `room_id` and `status` (status values match the spec's set). Fetches all beds. |
| 29 | Beds | POST | `/api/v1/beds` | `bedsService.save` | — | IMPLEMENTED BUT UNUSED | Not built. |
| 30 | Beds | DELETE | `/api/v1/beds/{record_id}` | `bedsService.remove` | — | IMPLEMENTED BUT UNUSED | Not built. |
| 31 | Room amenities | GET | `/api/v1/room-amenities` (`?id=`) | `roomAmenitiesService.list/getById` | — | IMPLEMENTED BUT UNUSED | Not built. |
| 32 | Room amenities | POST | `/api/v1/room-amenities` | `roomAmenitiesService.save` | — | IMPLEMENTED BUT UNUSED | Not built. |
| 33 | Room amenities | DELETE | `/api/v1/room-amenities/{record_id}` | `roomAmenitiesService.remove` | — | IMPLEMENTED BUT UNUSED | Not built. |
| 34 | User roles | GET | `/api/v1/user-roles` (`?id=`) | `userRolesService.list/getById` | — | IMPLEMENTED BUT UNUSED | Staff role assignment not built. |
| 35 | User roles | POST | `/api/v1/user-roles` | `userRolesService.save` | — | IMPLEMENTED BUT UNUSED | Same as #34. |
| 36 | User roles | DELETE | `/api/v1/user-roles/{record_id}` | `userRolesService.remove` | — | IMPLEMENTED BUT UNUSED | Same as #34. |
| 37 | Role permissions | GET | `/api/v1/role-permissions` (`?id=`) | `rolePermissionsService.list/getById` | — | IMPLEMENTED BUT UNUSED | Super-admin only. |
| 38 | Role permissions | POST | `/api/v1/role-permissions` | `rolePermissionsService.save` | — | IMPLEMENTED BUT UNUSED | Super-admin only. |
| 39 | Role permissions | DELETE | `/api/v1/role-permissions/{record_id}` | `rolePermissionsService.remove` | — | IMPLEMENTED BUT UNUSED | Super-admin only. |
| 40 | Health | GET | `/health` | `healthService.check` | — | IMPLEMENTED BUT UNUSED | Never called. The app has no "server reachable" check. Verified live: 200 "Service is healthy." (It doesn't report database status.) |

**Shared by all calls** (`src/api/client.ts`), verified by unit tests:
- A Bearer token is attached to everything except auth and health.
- A token about to expire is refreshed early.
- A 401 triggers one shared refresh, and the request is retried once.
- A 200 response with `success:false` is treated as an error.
- A response body that isn't the documented envelope raises a "contract" error.
- Server messages are shown to the user for 4xx errors only.

**Request typing:** all 14 request schemas (`LoginRequest`, `RefreshRequest` and 12 `*Upsert`) match the spec field for field, including required and optional flags.

## C. Module-wise Results

| Module (spec tag) | Ops | Used | Result |
|---|---|---|---|
| Authentication | 3 | 3 | **Partially integrated.** Wired end to end; success responses unverified (no working account). |
| Property & Building Management: properties | 3 | 3 | **Partially integrated.** Full CRUD UI; response shape and tenant scoping unverified. |
| Property & Building Management: buildings, floors, rooms, beds | 12 | 4 (GET only) | **Partially integrated.** Read-only counts; no management screens. |
| Property & Building Management: room amenities | 3 | 0 | **Not integrated** (service only). |
| Tenants | 3 | 0 | **Not integrated** (service only). |
| Users | 3 | 0 | **Not integrated** (service only). |
| User roles | 3 | 0 | **Not integrated** (service only). |
| Roles, Permissions, Role permissions | 9 | 0 | **Not integrated.** Intentionally out of scope (Super Admin). |
| Health | 1 | 0 | **Not integrated** (service only). |
| App modules with no API at all: Residents/KYC, Reservations, Rent/Payments, Deposits, Expenses, Complaints, Notices, Reports, Subscription, the whole Resident app | — | — | **Blocked by backend.** Placeholder screens state "No … endpoints yet" (`src/constants/modules.ts`). |

## D. Critical Issues

1. **No runtime verification is possible (blocker).** There's no working Owner or Resident test account (`demo@gmail.com` is rejected with 401). Every data screen is unproven against real responses.
2. **The login and refresh contract is guessed.** Token field names, where the role appears, and where `tenant_id` appears are assumptions in `authContract.ts`, marked `TODO(verify)`. If they're wrong, login fails with a "contract" error or shows the "role not recognised" screen.
3. **Role names are unknown.** Only the literal names `owner` and `resident` are recognised. The spec has a Roles resource with free-text names, so any other real name (e.g. "Owner", "PG Owner") gives the unknown-role screen.
4. **Tenant isolation depends entirely on the server.** No list endpoint accepts a tenant or property filter, and the app sends none. If the server doesn't limit results using the token, an owner would see other businesses' properties, buildings and beds. **This must be confirmed on the backend.**
5. **Property-level access is filtered on the phone.** The dashboard and property cards download *all* buildings, floors, rooms and beds, then group them by property on the phone. That's correct only if the server already restricts results to the owner; it will also get slow at scale (no pagination).
6. **The `tenant_id` needed to create a property is unverified.** If login doesn't return it, a brand-new owner can't create their first property (the form blocks and explains why).
7. **All response mappings are assumptions.** Properties are assumed to use PropertyUpsert field names; buildings, floors, rooms and beds are assumed to carry parent IDs. A mismatch is handled safely (an error message, never wrong data) but would break those screens.
8. **Update and delete behaviour is undocumented.** It's unknown whether POST-with-id replaces or merges (the app sends the full record to be safe), and whether deleting a property cascades to its buildings and beds.
9. **Mock and local-only data** (no fake data in production screens):
   - **Development Preview mode:** an in-memory store of sample properties, buildings and beds (`previewPropertyStore.ts`). It only works in development builds with `EXPO_PUBLIC_ENABLE_UI_PREVIEW=true`, every record is badged "Sample", nothing is sent to the API, and it uses a dummy tenant ID (`PREVIEW_TENANT_ID`). This is the **only hardcoded ID** in the app, and it's never used for real API calls.
   - **Property photos and resident visibility** are kept in memory on the phone only (`photos.ts`). They're labelled "Not uploaded" and never sent.
   - **Dashboard resident and rent figures** show "—" rather than invented numbers.
   - **Resident app, and Owner Residents, Finance and More modules:** placeholder screens with no API calls.
10. **Data refresh after changes is correct.** Save invalidates property lists and details; delete also refreshes inventory and clears the selected property. Inventory isn't refreshed after a property *save*, which is fine because saving a property doesn't change buildings or beds.
11. **No pagination, server search or filtering exists in the API.** Search and type filters on the Properties list work on the phone over the full list.

## E. Missing Integrations (documented APIs with no screen or workflow)

| API | What frontend work is needed |
|---|---|
| `POST`/`DELETE` buildings, floors, rooms, beds; `GET ?id=` for each | Building Management module: building, floor, room and bed screens and forms |
| room-amenities (GET, POST, DELETE) | Amenities on the room screens |
| tenants (GET, POST) | Business profile in Settings |
| users (GET, POST, DELETE) | Owner profile, and staff accounts |
| user-roles (GET, POST, DELETE) | Assigning roles to staff |
| `/health` | Optional "server unreachable or waking up" check on app start |
| roles, permissions, role-permissions; DELETE tenants | Super Admin only. **Not recommended** for the Owner/Resident app |

## F. Backend Limitations (frontend features that cannot work with the documented API)

- **Residents and KYC, reservations, rent and invoices, payments, deposits, expenses, complaints, notices and notifications, reports, subscription:** no endpoints exist.
- **The Resident app:** no "my stay", rent, complaints or profile endpoints, and no resident-scoped access.
- **Property photos:** no upload endpoint; only one `image_url` string. **Photo visibility for residents:** no field. Details are in `docs/PROPERTY_PHOTOS_BACKEND.md` at the repository root.
- **Property contact numbers, email, amenities, food, house rules, map location; property status values beyond `active`:** no fields.
- **Server-side filtering, pagination and search** (e.g. `?property_id=`, `page`): not supported.
- **Dashboard totals:** there are no summary endpoints, so occupancy is calculated on the phone from four full lists.
- **Response documentation:** every `data` is `any`, so the frontend can't be checked against a schema.

## G. Final Verdict

**The frontend is wired to the documented API but not yet proven to work with it. It isn't fully integrated.**

- **What is correct:** every request type, path, HTTP method and request body matches Swagger exactly. The auth plumbing (token attachment, refresh, logout, error handling) is complete and unit-tested against real captured error responses.
- **What is in use:** only **10 of 40** operations are used by any screen: auth, property CRUD, and read-only lists of buildings, floors, rooms and beds for counts. **30** have service functions but no screen.
- **What is unproven:** no successful data response has ever been received, because no valid login exists. Response mappings, role detection, the `tenant_id` source and tenant isolation are all **unverified assumptions**.
- **What has no API:** most PG modules (residents, rent, complaints and so on) have no backend endpoints. Their screens are honest placeholders, not mock integrations.

**Next step (needs your approval):**
1. Provide a test Owner account.
2. Then run read-only checks: login, `GET /properties`, `GET /beds`, `GET /roles`.
3. Use those real responses to confirm or correct `authContract.ts` and `propertyContract.ts`.
4. Confirm tenant isolation with the backend team.
