# PG ERP — Phase A Implementation Report: Structure Management

*4 Dec 2026. Status: **implemented and verified locally; not deployed.** Waiting for the owner's verification and approval. Resident Registration and Billing have not been started.*

## 1. Summary

Owners and Managers can now go through the whole structure flow in the mobile app: Property → Buildings → Floors → Rooms (with sharing capacity) → Beds (each with its own monthly rent) → see occupied and vacant beds.

- **No database migration was needed.** The existing tables already have room `capacity`, room and bed `monthly_rent`, and bed `status`. Alembic is still at version 0002, and no table, column, index, RLS policy or grant changed.
- **Backend:** optional parent filters (contract v0.2, decision D9) and server-side capacity rules (D1, D2). Both are additive, so v0.1.0 clients, including the current app build, work unchanged.
- **Mobile:** a new "Buildings, floors & rooms" section on Property details, with 5 new screens.
- **Real data:** the live run against the existing Supabase database used only labelled "ZZ DEV TEST" records. A SHA-256 fingerprint comparison taken before and after the run shows every real business, user and structure record unchanged.

## 2. Completed work against the 10 requested items

| # | Requirement | Where | Status |
|---|---|---|---|
| 1 | Buildings: create, list, edit, delete | Buildings screen, building form, ⋯ menu | Done |
| 2 | Floors: create, list, edit, delete | Building screen (floor list), floor form | Done. The first floor defaults to "0 – Ground floor", and later floors count up |
| 3 | Rooms: create, list, edit, delete | Floor screen (room list), room form | Done |
| 4 | Fixed sharing capacity | Room form: 1–6 sharing chips plus a numeric field (1–20) | Done |
| 5 | Beds: create, list, edit, delete | Room screen (bed list), bed form | Done. A new bed number is suggested as 101-A, 101-B, … |
| 6 | Per-bed rent; room rent is the default (D1) | Bed form is pre-filled with the room rent. Changing the room rent never changes existing beds | Done (tested on server and phone) |
| 7 | Occupied / available status | Status chips on the bed form; badges and "x occupied · y vacant · z beds" on property, building, floor and room | Done. Status is set manually until allocations exist (see gaps) |
| 8 | Parent filters | `GET /buildings?property_id`, `/floors?building_id\|property_id`, `/rooms?floor_id\|building_id\|property_id`, `/beds?room_id\|floor_id\|building_id\|property_id` | Done (contract v0.2) |
| 9 | Capacity enforcement (D2) | Server: 409 rules (section 4). Phone: the same rules are checked before saving | Done |
| 10 | Owner/Manager authorization and business isolation | Server: existing `require_manager` and tenant scoping, now also covering the filters. Phone: `properties.manage` permission gate | Done. Accountant and caretaker get 403. Another business gets 404 or an empty list |

## 3. Files changed

### Backend (`backend/`)

| File | Change |
|---|---|
| `app/common/crud.py` | `ResourceSpec.filters` adds optional parent filters to the generic list route (signature built per resource, so Swagger shows each filter) |
| `app/modules/buildings/service.py` | Filter: `property_id` |
| `app/modules/floors/service.py` | Filters: `building_id`, `property_id` |
| `app/modules/rooms/service.py` | Filters, plus the D2 capacity guard ("Room is in use.", "Capacity is too low.") |
| `app/modules/beds/service.py` | Filters, plus the "Room is full." guard (room row locked with `SELECT … FOR UPDATE`) and the occupied-bed guard on delete and move |
| `scripts/compare_contract.py`, `scripts/verify_deployment.py` | Treat added *optional query* parameters as additive (v0.2). Anything else still counts as a difference |
| `tests/api/test_structure_phase_a.py` | **New.** 10 API tests |
| `scripts/e2e_phase_a.py` | **New.** Live end-to-end check using only the labelled dev test accounts; cleans up after itself (soft delete) |
| `scripts/snapshot_real_data.py` | **New.** Read-only fingerprint of every non-test row, to prove that real data is untouched |

### Mobile (`mobile/src/`)

| File | Change |
|---|---|
| `api/services/crud.ts` | `list(filters?)` passes optional query parameters |
| `features/structure/structureContract.ts` | **New.** Typed parsers for building, floor, room and bed responses |
| `features/structure/structureApi.ts` | **New.** Loads one property's structure. Sends `property_id` and **also filters on the phone**, so it works against backends without v0.2 (the old backend and the deployed staging backend) |
| `features/structure/queries.ts` | **New.** React Query hooks. Saves and deletes refresh the structure and the inventory |
| `features/structure/structureForms.ts` | **New.** zod form schemas, defaults (room rent → bed rent, next bed letter), request bodies, capacity checks, occupancy counts |
| `features/structure/StructureUi.tsx` | **New.** Shared pieces: preview notice, permission check, occupancy line, edit/delete menu with confirmation |
| `screens/owner/structure/StructureListScreens.tsx` | **New.** Buildings, Building (floors) and Floor (rooms) screens |
| `screens/owner/structure/RoomScreen.tsx` | **New.** Room details, occupied/vacant counts, bed list, "Add bed" or "Room is full" |
| `screens/owner/structure/StructureFormScreen.tsx` | **New.** One add/edit form for building, floor, room and bed |
| `screens/owner/properties/PropertyDetailsScreen.tsx` | New "Buildings, floors & rooms" section with counts and a Manage button |
| `navigation/types.ts`, `navigation/OwnerNavigator.tsx` | 5 new stack routes |
| `i18n/locales/en.json` | `structure` texts and 4 validation messages |
| `constants/modules.ts` | Structure module note updated |
| `features/structure/__tests__/structureForms.test.ts` | **New.** 13 tests |
| `screens/owner/structure/__tests__/StructureScreens.test.tsx` | **New.** 10 screen tests |

### Documentation

- `docs/API_AND_DATABASE.md`: v0.2 filters, capacity and occupied-bed rules.
- `docs/openapi-v0.2.0.json`: new contract snapshot. v0.1.0 stays frozen.
- `PG_ERP_OWNER_WORKFLOW_GAP_ANALYSIS.md`: decision register now shows D1–D11 as approved on 4 Dec 2026.
- This report.

## 4. Migrations and API changes

**Migrations: none.** No SQL was run against the schema, and no backup or migration approval was needed. `check_api_exposure.py` after the work: alembic 0002, 0 tables without RLS, 0 tables reachable by public API roles.

**API contract v0.2 (additive):**

- Optional UUID query parameters on 4 list operations (item 8). They can be combined. A parent from another business returns an empty list. An invalid UUID returns 422. With no filter, the result is the same as v0.1.0.
- New 409 responses. They use the existing error envelope, and the `message` is short enough to show on the phone:

| Action | Rejected when | `message` |
|---|---|---|
| Add a bed, or move a bed to another room | The room already has `capacity` beds | `Room is full.` |
| Change room capacity | A bed in the room is occupied | `Room is in use.` |
| Change room capacity | Below the room's bed count | `Capacity is too low.` |
| Delete or move a bed | The bed is occupied | `Bed is occupied.` |

**Old backend compatibility:**

- The rules live in new-backend code, not in database constraints or triggers, so writes from the old backend (https://pg-erp.onrender.com) behave exactly as before.
- The contract comparison against the frozen v0.1.0 shows 40 operations and 0 differences. The only additions are the 4 optional parameters and the 2 earlier endpoints.

## 5. Test results (all run on 4 Dec 2026)

| Check | Result |
|---|---|
| Backend tests (`run.ps1 test`) | **52 passed** (10 new) |
| Backend lint and format (ruff) | All checks passed, 111 files formatted |
| Contract check (`compare_contract.py`) | 40 operations, **0 differences**; v0.2 additions reported as additive |
| Mobile TypeScript (`tsc --noEmit`) | 0 errors |
| Mobile ESLint | 0 problems |
| Mobile Jest | **21 suites, 186 tests passed** (23 new), including the full click-through flow: property → building → floor → 2-sharing room → beds at room rent → 3rd bed refused → occupied/vacant counts |
| Live end-to-end (`e2e_phase_a.py`, new backend run locally against the existing Supabase database, labelled test accounts) | **35/35 passed**: create all levels, 409 rules, filters, Manager actions, Accountant 403, other business 404 / empty, cleanup |
| Real-data fingerprint before vs. after | **Real data unchanged** (all 14 tables identical) |
| Database security (`check_api_exposure.py`) | alembic 0002; 0 tables without RLS; 0 tables exposed to public roles |
| Deployed staging `pg-erp-api-v2` (`verify_deployment.py`, read-only) | All checks passed (still running the earlier commit) |
| Old backend `/health` | Healthy |

## 6. Remaining gaps and notes

1. **Not deployed.** `pg-erp-api-v2` still runs the earlier commit, so the server-side filters and capacity rules are not live yet. Until then the app still works: it filters on the phone, and it applies the same capacity rules before saving. Deploying needs your approval. Production API URLs are unchanged.
2. **Phone check by you.** Everything above ran in automated tests and scripts. Please walk through the completion flow on your phone with a test business.
3. **"Occupied" is set by hand** with the bed status chips. It becomes automatic when resident allocations arrive (Phase C). The capacity-freeze rule (D2) currently treats an occupied bed as an active resident.
4. **Leftover test rows.** The live run soft-deleted its "ZZ DEV TEST – Phase A" records. They stay in the database, hidden, until the approved fingerprint cleanup (`dev_test_accounts.py`) is run with your approval.
5. **Minor items:**
   - `total_floors` and `total_rooms` are planning numbers that you type in; they are not counted.
   - Bed status labels in the existing status badge are English only; Hindi and Gujarati translations are pending for the whole app.
   - Room amenities (`/room-amenities`) have no screen yet.
6. **Not started, as instructed:** Resident Registration, Billing, and everything after them.

## 7. Approvals requested

1. Verify Phase A on your phone.
2. Approve deploying the new backend commit to the **staging** service `pg-erp-api-v2` (the production URL and the old backend are not touched).
3. Approve the next phase when you are satisfied.
