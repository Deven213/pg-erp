# PG ERP — Owner Workflow Gap Analysis (Phase 1)

**Date:** 4 Dec 2026 · **Commit inspected:** `fa08eba` (`main`) · **Status:** analysis only. No code, schema, data, settings or deployments were changed.

**Inputs:** the 10 approved Owner business rules (section 1); the backend source (`backend/app`); the mobile source (`mobile/src`); the live database, inspected read-only.

**How this was verified**

| Check | Result |
|---|---|
| Live database, read-only (`scripts/check_api_exposure.py`) | 14 tables (13 application + `alembic_version`), Alembic version **0002**, RLS on all tables |
| Backend tests (`run.ps1 test`) | **42 passed** (run today) |
| API contract (`run.ps1 contract`) | 40 operations, **0 differences** (run today) |
| Mobile tests | 19 suites / **163 passed** on 3 Dec 2026 at `b2bd6e3`. Mobile code is unchanged since then (`git diff b2bd6e3 HEAD -- mobile` is empty), so I did not re-run them |
| Column-level schema | `backend/app/modules/*/models.py`, which match the live schema according to `backend/docs/database/EXISTING_SCHEMA.md` (generated read-only, 2 Dec 2026) |

Everything under "Proposed" in this report is a **proposal for approval**. None of those tables, fields or endpoints exists today.

---

## 1. Approved business rules (reference numbers used below)

| # | Rule |
|---|---|
| R1 | Rent is charged per bed, per resident, monthly |
| R2 | Room sharing capacity is fixed when the room is configured (2-, 3-, 4-sharing…) |
| R3 | A bed can have only one active resident allocation at a time |
| R4 | Owner or Manager registers residents |
| R5 | Owner decides each resident's first-month rent method: full month or prorated |
| R6 | Owner configures the rent due date |
| R7 | Security deposit is configurable per resident |
| R8 | Partial rent payments must be supported |
| R9 | Security deposits are tracked separately from rent collections |
| R10 | Historical invoices and payments must not change when room rent is updated |

---

## 2. Current implementation status

| Area | Status | Evidence (source of truth) |
|---|---|---|
| Properties | **Implemented and verified** | Backend: `modules/properties` CRUD, tenant-scoped, tests in `test_crud.py` / `test_tenant_isolation.py`, 57/57 live E2E run on 3 Dec (`f683b72`). Mobile: list, details, 4-step add/edit form, delete, switcher (`screens/owner/properties/*`, `features/properties/*`), tests in `PropertyScreens.test.tsx` and others. Photos are stored on the device only; there is no upload API |
| Buildings | **Backend only** | `modules/buildings` CRUD + tests. Mobile only *reads* buildings to count them (`features/inventory/inventory.ts`); there is no screen to add, edit or delete one |
| Floors | **Backend only** | `modules/floors` CRUD + tests. Mobile reads them for counts only |
| Rooms | **Backend only** | `modules/rooms` CRUD + tests. Mobile reads them for counts only |
| Beds | **Backend only** | `modules/beds` CRUD + tests. Mobile reads them for counts and a bed-status breakdown on Property Details. No bed management UI |
| Room sharing and capacity | **Partially implemented** (backend) | `rooms.capacity` (int, `CHECK capacity > 0`) and `rooms.room_type` (free text, ≤50) exist. **Not enforced:** the number of beds in a room may exceed `capacity`, and `capacity` can be edited at any time (`modules/rooms/service.py` and `modules/beds/service.py` have no such check). Nothing in the code describes "N-sharing" |
| Per-bed rent | **Partially implemented** (backend) | `beds.monthly_rent` (Numeric, `>= 0`, required) exists, but so does `rooms.monthly_rent` (also required). It isn't defined which one is authoritative. Nothing uses either for billing, and there is no rent history |
| Resident registration | **Not implemented** | No residents table or endpoint. The `roles` table has no `resident` role (`core/permissions.py` docstring). The mobile Residents tab renders `OwnerTabRootScreen moduleKey="residents"`, a placeholder; `constants/modules.ts` says "No resident, guardian or KYC endpoints yet" |
| KYC | **Not implemented** | No table, fields, file storage or endpoint |
| Bed allocation | **Not implemented** | The only related fact is `beds.status` (`available`, `occupied`, `reserved`, `maintenance`, `inactive`), which any Owner/Manager can set by hand. There is no allocation record and no one-resident-per-bed rule (`beds/service.py`: "Occupancy rules … will live here once resident stays exist") |
| Check-in / check-out | **Not implemented** | No dates, records or endpoints |
| First-month rent calculation | **Not implemented** | — |
| Monthly invoices | **Not implemented** | Mobile Finance tab is a placeholder (`moduleKey="finance"`: "No invoice or payment endpoints yet") |
| Due dates | **Not implemented** | No setting on `tenants`, `properties` or anywhere else |
| Payments | **Not implemented** | — |
| Security deposits | **Not implemented** | Placeholder module `deposits` ("No deposit endpoints yet") |

**Mobile only:** nothing. The occupancy figures on the dashboard and Property Details are calculated on the phone from backend structure data. They are not a separate feature.

---

## 3. What exists today in detail

### 3.1 Database (live, read-only)

```
tenants ─┬─< users ─< auth_sessions
         ├─< user_roles >─ roles ─< role_permissions >─ permissions
         └─< properties ─< buildings ─< floors ─< rooms ─┬─< beds
                                                          └─< room_amenities
```

Fields relevant to the Owner workflow:

| Table | Fields | Notes |
|---|---|---|
| `rooms` | `floor_id`, `room_number` (unique per floor among active rows), `room_type`, `capacity`, `monthly_rent`, `description`, `status` | Capacity isn't linked to bed count |
| `beds` | `room_id`, `bed_number` (unique per room among active rows), `bed_type`, `monthly_rent`, `status` (5 allowed values) | No tenant_id column; isolation goes through room → floor → building → property |
| `tenants` | business profile only | No billing settings |
| `users` | `tenant_id`, `full_name`, `email`, `mobile_number`, `password_hash`, … | Staff logins. Could later link to residents for the resident app |

**Shared database warning:** the old production backend uses this same database. Adding new tables doesn't affect it. Changing what existing columns mean (for example making `beds.status` server-controlled) could, so section 6.1 keeps such changes inside the new backend's logic.

### 3.2 Backend API

The 40 v0.1.0 operations, plus `GET /api/v1/auth/me` and `GET /health/database`. Structure resources all follow the same generic pattern (`common/crud.py`):

- `GET /api/v1/<resource>`: all active records in the caller's business, or one with `?id=`. **There are no parent filters** (no `?property_id=`, `?room_id=`), so the app fetches every bed in the business and groups them on the phone.
- `POST /api/v1/<resource>`: create, or partially update when `id` is sent.
- `DELETE /api/v1/<resource>/{record_id}`: soft delete. Refused with 409 `Record still in use.` while active children exist.
- Access: `require_manager` (owner, manager, super_admin) for read, write and delete on properties, buildings, floors, rooms, beds and room amenities.

### 3.3 Mobile

- `src/api/endpoints.ts` and `src/api/services/resources.ts` already have typed services for buildings, floors, rooms, beds and amenities (`types/models.ts`: `RoomUpsert`, `BedUpsert`, `BED_STATUSES`). Only `features/inventory/inventory.ts` uses them, to read counts.
- Owner stack routes (`navigation/types.ts`): `OwnerTabs`, `OwnerModule`, `PropertyDetails`, `PropertyForm`. No structure, resident or finance routes.
- Tabs: Home, Properties, **Residents (placeholder)**, **Finance (placeholder)**, More.

### 3.4 Tenant isolation and permissions (verified in code and tests)

- Every structure query is scoped to the caller's business through the property join (`common/scoping.py: restrict`). A parent in another business answers 404 (`require_parent`).
- Tests cover: cross-business list/read/update/delete (`test_other_business_cannot_list_read_update_or_delete`), creating into another business, user/role isolation, residents refused on management endpoints, manager allowed and accountant refused (`test_manager_can_manage_but_accountant_cannot`).
- Owner and manager have **identical** access today (`MANAGE_ROLES`). There are no owner-only rules yet. R5 and R6 say "Owner decides/configures", so decision D6 below is needed.

---

## 4. Proposed end-to-end Owner workflow

```mermaid
flowchart TD
  A[1. Property set up] --> B[2. Buildings / floors]
  B --> C[3. Rooms: sharing capacity fixed, default rent]
  C --> D[4. Beds: one per capacity slot, per-bed rent]
  S[Business billing settings: rent due day] --> F
  D --> E[5. Register resident + KYC]
  E --> F[6. Allocate bed = check-in<br/>rent snapshot, first-month method, deposit agreed]
  F --> G[7. First invoice generated<br/>full or prorated]
  F --> H[8. Deposit recorded<br/>separate ledger]
  G --> I[9. Monthly invoices on due day]
  I --> J[10. Payments, partial allowed]
  J --> K[Invoice status: unpaid / partially paid / paid]
  F --> L[11. Check-out<br/>bed freed, deposit refund/deduction]
```

1. **Configure the structure:** property → building → floor → room (sharing capacity, e.g. 3) → beds (at most `capacity`, each with its own monthly rent; the room's rent pre-fills new beds).
2. **Set the rent due day** once for the business (or per property; decision D3).
3. **Register the resident:** personal details, emergency contact, KYC documents.
4. **Check in:** choose an available bed. Record the check-in date, the bed's current rent as this resident's agreed rent (snapshot), the first-month method (full or prorated), and the agreed deposit. The bed becomes occupied automatically. A second active allocation on that bed is refused (R3).
5. **First invoice** is created at check-in using the chosen method (R5).
6. **Deposit:** record the amount due and each collection in the deposit ledger, never as rent (R9).
7. **Monthly invoices** are created for every active allocation for each period, due on the configured day (R6), at the allocation's agreed rent (R10).
8. **Payments:** record any amount up to the outstanding balance. The invoice becomes partially paid, then paid (R8).
9. **Check out:** set the check-out date and end the allocation; the bed becomes available. Then settle the deposit (refund, or deduction with a reason).

---

## 5. Rent calculation rules and examples

All money is stored as `NUMERIC(12,2)` and calculated **on the server** with Python `Decimal`, never floating point. The app only displays server results. The rounding rule below is a proposal (decision D4).

**Rule A: agreed rent.** At check-in the bed's `monthly_rent` is copied into the allocation (`agreed_monthly_rent`). Later changes to bed or room rent never change existing invoices or existing allocations (R10). To change an existing resident's rent, the Owner makes an explicit rent revision with an effective date, which affects only invoices for later periods.

**Rule B: billing period.** Calendar months, proposed: 1st to last day of the month. Invoice due date = the configured due day of that month. Due days are limited to 1–28 so that every month has the date (decision D3).

**Rule C: first month.**
- *Full month:* first invoice = agreed rent, whatever the check-in day.
- *Prorated:* first invoice = agreed rent × occupied days ÷ days in that month, where occupied days run from the check-in date to the month's last day inclusive, rounded to the nearest rupee (half up).
- First invoice due date: the check-in date (proposed; decision D5).

**Rule D: partial payments.** An invoice's paid amount is the sum of its non-void payments. Status: `unpaid` (0), `partially_paid` (0 < paid < amount), `paid` (paid = amount). Payments larger than the balance are refused in the first release (decision D7).

**Rule E: deposits** live in their own ledger. A deposit is never counted as rent. Using a deposit against unpaid rent is a separate, explicit step at check-out, recorded in both ledgers (decision D8).

**Examples** (agreed rent ₹9,000):

| Case | Calculation | First invoice |
|---|---|---|
| Check-in 12 Mar 2027, **full** month | — | **₹9,000.00** |
| Check-in 12 Mar 2027, **prorated** (31-day month, 12–31 = 20 days) | 9,000 × 20 ÷ 31 = 5,806.45 | **₹5,806.00** |
| Check-in 20 Feb 2027, **prorated** (28-day month, 20–28 = 9 days) | 9,000 × 9 ÷ 28 = 2,892.86 | **₹2,893.00** |
| Check-in 1 Apr 2027, prorated (30 days, all 30 occupied) | 9,000 × 30 ÷ 30 | **₹9,000.00** |

| Partial payments (April invoice ₹9,000, due day 5) | Paid | Balance | Status |
|---|---|---|---|
| 1 Apr: invoice created | 0 | 9,000 | unpaid |
| 4 Apr: ₹5,000 by UPI | 5,000 | 4,000 | partially_paid |
| 10 Apr: ₹4,000 cash | 9,000 | 0 | paid |
| 11 Apr: another ₹500 | refused: more than balance | — | — |

| Rent change (R10) | Effect |
|---|---|
| Bed rent changed from ₹9,000 to ₹9,500 on 15 Apr | April and earlier invoices stay ₹9,000. The current resident stays at ₹9,000 until the Owner records a rent revision. A new resident checking in on 20 Apr is snapshotted at ₹9,500 |

| Deposit (R7, R9) | Deposit ledger | Rent ledger |
|---|---|---|
| Agreed ₹15,000 at check-in | due 15,000 | unchanged |
| Collected ₹10,000 + later ₹5,000 | collected 15,000, balance 0 | unchanged |
| Check-out: deduct ₹1,200 for damage, refund ₹13,800 | deduction 1,200 (reason), refund 13,800 | unchanged |

---

## 6. Database and API gaps

### 6.1 Changes to what exists (new-backend logic only; no column changes needed)

| Gap | Rule | Proposal |
|---|---|---|
| Bed count can exceed `rooms.capacity` | R2 | Refuse creating or reactivating a bed when the room already has `capacity` active beds (409) |
| `capacity` can be changed freely | R2 | Refuse lowering capacity below the current active bed count. Refuse any capacity change while the room has active allocations (decision D2) |
| Two rent fields | R1 | `beds.monthly_rent` is the billing rate. `rooms.monthly_rent` is the default that pre-fills new beds (decision D1) |
| `beds.status` set by hand, including `occupied` | R3 | Once allocations exist: `occupied` is set and cleared only by check-in/check-out. Manual edits stay allowed for `available`, `maintenance`, `inactive` on beds without an active allocation |
| Rooms, beds and residents can be deleted while allocations exist | R3, R10 | Add allocations to the "active children" delete guard; never hard-delete billing records |
| No parent filters on lists | — | Phase A needs them for structure screens (rooms of a floor, beds of a room). Adding query parameters changes existing v0.1.0 operations, so `compare_contract.py` would report differences. **Decision D9:** either accept them as a documented contract v0.2 change, or keep filtering on the phone |

### 6.2 New tables (proposed)

Every new table gets `id`, `tenant_id` (direct column, indexed, for simple scoping), `is_deleted`, `created_at`, `updated_at`, `created_by`. Every migration enables RLS and revokes `anon`/`authenticated`, as `0002` does.

| Table | Key fields | Constraints |
|---|---|---|
| `billing_settings` | `tenant_id` (unique), optionally `property_id`, `rent_due_day` (1–28), `default_first_month_method` | One row per business (or per property; D3) |
| `residents` | `full_name`, `mobile_number`, `email`, `date_of_birth`, `gender`, `permanent_address`, `emergency_contact_name`, `emergency_contact_phone`, `occupation/institution`, `status` (`registered`, `active`, `checked_out`), `user_id` (nullable, for the future resident app) | Mobile number unique per business among active rows |
| `resident_kyc_documents` | `resident_id`, `document_type` (Aadhaar, PAN, passport, driving licence, college/company ID…), `document_number_masked` (last 4 digits only), `storage_key`, `verification_status`, `verified_by`, `verified_at` | Files in a private bucket, served only through backend-signed short-lived URLs (D10) |
| `bed_allocations` | `resident_id`, `bed_id`, `check_in_date`, `check_out_date`, `status` (`active`, `ended`, `cancelled`), `agreed_monthly_rent`, `first_month_method` (`full`, `prorated`), `deposit_amount_agreed`, `notes` | **Partial unique index: one `active` allocation per bed (R3) and one per resident.** `check_out_date >= check_in_date` |
| `allocation_rent_revisions` | `allocation_id`, `monthly_rent`, `effective_from`, `reason` | History of agreed rent (R10) |
| `invoices` | `invoice_number` (unique per business), `resident_id`, `allocation_id`, `period_start`, `period_end`, `due_date`, `amount`, `calculation` (`full`/`prorated`, days), `status` (`unpaid`, `partially_paid`, `paid`, `void`), `void_reason` | Unique (allocation, period) among non-void rows. Amount never edited after issue: corrections void and reissue (R10) |
| `payments` | `invoice_id`, `resident_id`, `amount` (> 0), `paid_on`, `method` (cash, UPI, bank transfer, cheque, card), `reference`, `received_by`, `idempotency_key`, `status` (`recorded`, `void`), `void_reason` | Unique idempotency key per business; never deleted, only voided (R8, R10) |
| `deposit_transactions` | `resident_id`, `allocation_id`, `type` (`agreed`, `collected`, `deduction`, `refund`), `amount`, `transaction_date`, `method`, `reason` | Separate from invoices and payments (R9) |

### 6.3 New endpoints (proposed, additive under `/api/v1`)

| Method and path | Purpose | Access |
|---|---|---|
| `GET/POST /billing-settings` | Read or set the due day and default first-month method | read: Owner/Manager · write: D6 |
| `GET/POST/DELETE /residents` | Register, list, update; soft delete only without allocations or invoices | Owner/Manager |
| `GET/POST /residents/{id}/kyc-documents`, upload URL | KYC metadata and files | Owner/Manager |
| `GET /allocations` | Active and past allocations (filter by resident, bed, status) | Owner/Manager |
| `POST /allocations/check-in` | Allocate a bed. Snapshots rent, records method and agreed deposit, sets the bed occupied, creates the first invoice. **One transaction** | Owner/Manager (method choice: D6) |
| `POST /allocations/{id}/check-out` | End the allocation and free the bed. Returns open dues and deposit balance | Owner/Manager |
| `POST /allocations/{id}/rent-revisions` | Change agreed rent from a date | D6 |
| `GET /invoices` | By resident, period, status; includes paid amount and balance | Owner/Manager |
| `POST /invoices/generate` | Create the month's invoices for all active allocations. Idempotent per period | Owner/Manager |
| `POST /invoices/{id}/void` | Void with reason (only when no payments are recorded) | D6 |
| `GET/POST /payments`, `POST /payments/{id}/void` | Record (partial allowed) or void with reason | Owner/Manager |
| `GET/POST /deposits` | Deposit ledger per resident: collect, deduct, refund | Owner/Manager |

Check-in, check-out, invoice generation and voiding are **action endpoints**, not the generic upsert: they change several tables together and must apply business rules in one database transaction.

---

## 7. Mobile UI gaps

| Screen / flow | Exists? | Needed |
|---|---|---|
| Structure manager (property → buildings → floors → rooms → beds) | No (read-only counts) | List and add/edit/delete screens for each level; room form with sharing capacity; bed form with rent pre-filled from the room; bed status chips |
| Bed board / occupancy view | Partial (status counts only) | Per-room bed grid: available, occupied (resident name), reserved, maintenance |
| Residents tab | Placeholder | Resident list with search and filters, resident profile, register form |
| KYC capture | No | Document type, masked number, camera/gallery capture, verification status (needs the upload API) |
| Check-in wizard | No | Pick resident → pick available bed → check-in date → rent (pre-filled snapshot) → first-month method with live preview from the server → deposit → confirm |
| Check-out flow | No | Date, dues summary, deposit settlement |
| Finance tab | Placeholder | Invoices by month and status, invoice detail with payment history, generate month's invoices |
| Record payment | No | Amount (≤ balance), date, method, reference; partial allowed |
| Deposit ledger | No | Per resident: agreed, collected, deducted, refunded, balance |
| Billing settings | No | Due day, default first-month method (in More → Settings) |
| Dashboard | Counts from structure only | Occupancy from allocations, dues collected and outstanding |

Supporting work: new services in `src/api/services/`, contract parsers like `propertyContract.ts`, new capabilities in `auth/capabilities.ts` (`residents.manage`, `billing.manage`, `payments.record`, and an owner-only one if D6 requires it), i18n keys, and updating `constants/modules.ts` `apiStatus`.

---

## 8. Security and authorization requirements

1. **Tenant isolation:** every new table has `tenant_id`. Every query goes through `restrict()`. Cross-business ids answer 404. A check-in must prove the resident **and** the bed belong to the caller's business (bed via room → … → property).
2. **Roles:** Owner and Manager can do the R4 operations (register residents). For R5/R6 ("Owner decides/configures"), decision D6 sets whether Managers may set the first-month method, due day, rent revisions and voids. Whatever is chosen is enforced in the backend first; the mobile capability map only mirrors it.
3. **Accountant and caretaker:** no access until a permission matrix is agreed. A likely future rule is that an accountant can record payments.
4. **Immutable money records:** invoices and payments are never updated in place or hard-deleted. Corrections are voids with a reason, `voided_by` and `voided_at`. Every money record stores `created_by`.
5. **Idempotent payment recording:** the mobile client retries after a token refresh, so `POST /payments` takes an idempotency key to avoid double entries.
6. **Concurrency:** check-in locks the bed row (`SELECT … FOR UPDATE`) and relies on the partial unique index, so two simultaneous check-ins cannot both succeed (R3).
7. **KYC privacy:** store only masked ID numbers; files in a private bucket; short-lived signed URLs; never log KYC data. Treat this as personal data under India's Digital Personal Data Protection Act 2023 and get a legal check on retention and Aadhaar handling before launch.
8. **Database:** every migration enables RLS and revokes `anon`/`authenticated`. `check_api_exposure.py` must report 0 exposed tables afterwards.
9. **Tests:** each new endpoint gets success, 401, 403 (accountant/caretaker; Manager where D6 restricts), 404 cross-business, 409 (double allocation, capacity, delete guards), 422, and calculation tests for every rent example in section 5.

---

## 9. Decision register

*Updated 4 Dec 2026. The owner approved D1–D11 as recommended and decided D12.*

| # | Decision | Status | Recommendation / decision |
|---|---|---|---|
| D1 | Which rent bills: bed or room? | **Approved 4 Dec 2026** | Bed rent bills; room rent is the default for new beds |
| D2 | May capacity change after setup? | **Approved 4 Dec 2026** | Only while the room has no active allocations, and never below the active bed count |
| D3 | Due day per business, per property or per resident? Allowed range? | **Approved 4 Dec 2026** | Per business, with an optional per-property override; days 1–28 |
| D4 | Proration rounding | **Approved 4 Dec 2026** | Days in the actual month, inclusive; round to the nearest rupee, half up |
| D5 | When is the first invoice due? Does the check-in month's invoice also follow the due day? | **Approved 4 Dec 2026** | Due on the check-in date; monthly invoices from the next month |
| D6 | Can a Manager set the first-month method, due day, rent revisions and voids? | **Approved 4 Dec 2026** | Manager may set the first-month method at check-in. Due day, rent revisions and voids are Owner-only |
| D7 | Overpayments or advance payments | **Approved 4 Dec 2026** | Refuse in release 1; add an advance/credit ledger later |
| D8 | Deposit against unpaid rent at check-out | **Approved 4 Dec 2026** | Allowed only as an explicit, recorded settlement step |
| D9 | Parent filters on structure list endpoints (contract change) | **Approved 4 Dec 2026** | Accept as contract v0.2 (additive, optional query parameters) |
| D10 | KYC file storage | **Approved 4 Dec 2026** | Supabase Storage private bucket in the **existing** project, accessed via the backend; masked numbers only |
| D11 | Last-month proration on check-out, and notice period | **Approved 4 Dec 2026** | Not in the approved rules; define before building check-out billing |
| D12 | Database for development and new features | **Decided by the owner, 4 Dec 2026** | **Use the existing Supabase PostgreSQL database. No new Supabase project or database will be created.** All work follows the safeguards in 9.1 |

### 9.1 D12 safeguards (owner requirements, binding for every migration)

| # | Requirement | How it will be met |
|---|---|---|
| 1 | No new Supabase project or database | All migrations target the existing database. Backend tests keep using the in-memory test database, which is not a Supabase database |
| 2 | Preserve the database and all production records | Migrations are **additive only**: `CREATE TABLE`, new nullable columns or columns with defaults, new indexes and constraints on **new** tables. No `UPDATE`, `DELETE`, `DROP` or `TRUNCATE` of existing data |
| 3 | Old Render backend keeps working | No renamed, removed or retyped columns; no new `NOT NULL` column without a default on an existing table; no new checks or triggers on existing tables. New rules (capacity, bed occupancy) are enforced in the new backend's code, not in the database, so the old backend's writes are not refused. `https://pg-erp.onrender.com/health` and a read-only smoke test of the old service are run after every migration |
| 4 | Inspect before migrating | Read-only run of `inspect_db.py`, `inspect_details.py` and `check_api_exposure.py`: tables, columns, constraints, indexes, RLS policies, grants and default privileges. The report is saved without credentials and compared with the previous one |
| 5 | Migration plan first | For each phase: a written plan listing every new table, column, relationship and index, plus the reviewed SQL (`alembic upgrade head --sql`), shown to the owner **before** anything runs |
| 6 | No changes to existing data, tables, roles or permissions without explicit approval | Existing tables are only referenced (foreign keys from new tables). Adding the `resident` role row (needed later for the resident app) is listed separately and needs its own approval |
| 7 | Recoverable backup, verified, before schema changes | `pg_dump` custom-format backup (schema + data of `public`) taken just before each migration and stored on `E:` **outside the repository** (it contains personal data and password hashes). Verified by `pg_restore --list` (archive readable, every table present) and per-table row counts compared with the live database. Supabase's own backup/restore options on the current plan are checked and noted. A full test restore would need a second database, which D12 excludes, so it will not be done unless you approve a temporary local one |
| 8 | Backward-compatible migrations | Each migration has a tested `downgrade` that drops only the objects it created. New foreign keys from new tables to `beds`, `rooms` and `users` use `ON DELETE RESTRICT`. **Known risk:** if the old backend ever hard-deletes a bed, room or user that a new record references, that delete would now be refused. The old backend's delete behaviour cannot be read from this repository, so it is checked against the live old API before Phase C2 |
| 9 | Labelled test records, cleaned up safely | Test data uses the existing `ZZ DEV TEST` businesses and `devtest.*@example.com` users only. Cleanup follows the existing plan-first, fingerprint-locked process (`dev_test_accounts.py plan` → your approval → `cleanup <fingerprint>`) |
| 10 | Verify after every migration | `check_api_exposure.py` (RLS on and no `anon`/`authenticated` access for every table, including new ones), `verify_readonly.py`, backend tests, the 40-operation contract check, `verify_deployment.py` against `pg-erp-api-v2`, the old backend's health check, and a per-table row-count comparison showing existing data unchanged |

**Approvals per migration:** (1) the migration plan and SQL, (2) taking the backup, (3) applying the migration, (4) any test-data cleanup. Each is a separate approval.

---

## 10. Prioritized implementation roadmap

```mermaid
flowchart LR
  P0[P0 Decisions + migration safeguards] --> A[A Structure hardening + structure screens]
  A --> B[B Residents + KYC]
  P0 --> S[C1 Billing settings]
  B --> C[C2 Allocation / check-in / check-out]
  S --> C
  C --> D[D Invoices + first-month calc]
  D --> E[E Payments, partial]
  C --> F[F Deposit ledger]
  E --> G[G Dashboard + dues reports]
  F --> G
```

Each phase ships backend and tests, then mobile, and each migration is applied only with approval.

| Phase | Scope | Depends on | Acceptance criteria |
|---|---|---|---|
| **P0** | Approve D1–D11 (D12 decided: existing database); prepare the backup and verification procedure from 9.1 | — | Decisions recorded in this document; a backup has been taken and verified read-only once as a dry run, with no schema change |
| **A. Structure** | Backend: capacity enforcement, bed-rent authority, delete guards ready for allocations, parent filters (if D9). Mobile: structure manager screens and bed board | P0 | A room with capacity 3 refuses a 4th bed (409). Capacity can't drop below the bed count. An Owner can create property → building → floor → room → beds from the phone. Cross-business ids return 404. Backend and mobile tests green; contract check passes or the v0.2 changes are documented |
| **B. Residents + KYC** | `residents` and `resident_kyc_documents` tables (migration with RLS), endpoints, mobile Residents tab, register form, profile, KYC capture | A (navigation), D10 | Owner and Manager can register, edit and list residents; accountant gets 403; duplicate mobile number in the same business returns 409; KYC files are not publicly reachable; masked numbers only |
| **C1. Billing settings** | `billing_settings`, endpoint, settings screen | P0 (D3, D6) | Due day is limited to the agreed range; only the allowed roles can change it |
| **C2. Allocation** | `bed_allocations`, `allocation_rent_revisions`, check-in/check-out endpoints, check-in wizard, check-out flow | A, B, C1 | A second active allocation on a bed or for a resident is refused, including two simultaneous requests. Bed status follows check-in and check-out. The rent snapshot is stored. Changing bed rent afterwards leaves the allocation unchanged |
| **D. Invoices** | `invoices`, first invoice at check-in, monthly generation (idempotent), void, Finance tab | C2 | Every example in section 5 produces the shown amount. Running generation twice for a month creates no duplicates. Changing rent never alters existing invoices (R10). Voiding requires a reason |
| **E. Payments** | `payments`, record and void, invoice balance and status, payment UI | D | Partial payments move invoice status unpaid → partially_paid → paid. Overpayment is refused (D7). A retried request with the same idempotency key records once. Payments can't be deleted |
| **F. Deposits** | `deposit_transactions`, deposit ledger UI, settlement at check-out | C2 | Deposit totals never appear in rent totals (R9). The per-resident agreed amount is respected (R7). Deductions require a reason |
| **G. Dashboard and reports** | Occupancy from allocations, dues and collections summaries | E, F | Dashboard figures match the sum of underlying records for test data |

**Recommended starting point after approval:** P0 decisions, then **Phase A**. It needs no new tables (only rules in the new backend plus mobile screens), it unblocks everything else, and it makes R2 and R1 true before any money is involved.

---

## 11. What I did not verify

- The old production backend's behaviour (its code is not in this repository). New tables won't affect it. Any change to how it reads `beds.status` or rent should be checked with whoever maintains it.
- Legal requirements for KYC storage. These are flagged as a review item, not decided.
- Mobile tests were not re-run today. Mobile code is identical to the 3 Dec run that passed 163/163.
