# PG ERP — Architecture

Verified against commit `b2bd6e3` (3 Dec 2026). Summary and system diagram: [PG_ERP_DEVELOPER_HANDOVER.md, section B](../PG_ERP_DEVELOPER_HANDOVER.md#b-system-architecture). Older design history: [ARCHITECTURE_AUDIT_AND_ROADMAP.md](ARCHITECTURE_AUDIT_AND_ROADMAP.md) (written before the new backend existed; parts are superseded).

## Request lifecycle

```mermaid
sequenceDiagram
  participant S as Screen / feature hook
  participant C as mobile api/client.ts
  participant R as backend router (crud.py)
  participant D as api/deps.py
  participant V as service + scoping.py
  participant DB as PostgreSQL
  S->>C: resourceService.list() via TanStack Query
  C->>C: attach Bearer token (refresh first if about to expire)
  C->>R: GET /api/v1/properties
  R->>D: read_dep (require_manager)
  D->>DB: load user + roles (token role claims ignored)
  D-->>R: Principal(user_id, tenant_id, roles) or 401/403
  R->>V: list(principal)
  V->>DB: SELECT ... WHERE tenant_id = principal.tenant_id AND NOT is_deleted
  V-->>R: records
  R-->>C: {success, message, errorMessage, data}
  C-->>S: data (envelope unwrapped) or ApiError
  Note over C: on 401 → one shared /auth/refresh, then retry once
```

## Mobile navigation

```mermaid
flowchart TD
  Root[RootNavigator] -->|restoring| Splash[SplashScreen]
  Root -->|restoreFailed| Restore[RestoreFailedScreen]
  Root -->|signedOut| Auth[AuthNavigator: LoginScreen]
  Root -->|signedIn, owner or manager| Owner[OwnerNavigator: tabs + property stack]
  Root -->|signedIn, resident| Resident[ResidentNavigator: placeholder tabs]
  Root -->|signedIn, other role| Unsupported[UnsupportedRoleScreen]
```

Only one tree is mounted at a time, so owner screens can never render for a resident. Development "UI preview" (`src/dev/`) can open the Owner or Resident tree without signing in when `EXPO_PUBLIC_ENABLE_UI_PREVIEW=true` in a development build.

## Mobile code map (`mobile/`)

```
index.ts, App.tsx         entry
app.json                  Expo config (name "PG ERP", package com.pgerp.app, image-picker permissions)
src/
  api/                    client.ts (axios, envelope, refresh), errors.ts, endpoints.ts,
                          services/ (auth, crud, resources), types/ (envelope, models)
  auth/                   session.ts (Zustand), tokenStorage.ts (SecureStore), authContract.ts (parse tokens/roles),
                          capabilities.ts (role → capability)
  components/             common/ (UI kit), feedback/ (loading/error/empty/offline), property/ (switcher)
  config/env.ts           EXPO_PUBLIC_API_BASE_URL (+ default), API timeout
  constants/modules.ts    module list and API readiness
  dev/                    UI preview (development only)
  features/               properties/ (contract, api, queries, form, photos, steps), inventory/
  hooks/                  useNetworkStatus
  i18n/                   en (complete), hi, gu (partial)
  navigation/             Root, Auth, Owner, Resident navigators; types.ts (route params); tab bar options
  providers/              AppProviders, queryClient, ToastProvider
  screens/                auth/, owner/ (+ properties/), resident/, shared/
  store/propertyContext.ts  selected property
  test-utils/             fixtures (incl. recorded new-backend responses), JWT helper
  theme/                  colors, typography, spacing
  utils/                  format, validation
scripts/                  create-test-owner.ps1, inspect-login.ps1 (older helpers for the old backend)
docs/API_FRONTEND_INTEGRATION_AUDIT.md
```

## Backend code map (`backend/`)

```
app/
  main.py                 create_app(): middleware, error handlers, routers
  core/                   config, database, security (Argon2, JWT, refresh tokens), permissions (roles, Principal),
                          exceptions (envelope errors), responses, logging
  api/deps.py             DB session, get_principal, require_manager, require_super_admin
  api/v1/router.py        mounts module routers under /api/v1
  common/                 models (mixins), schemas, crud (ResourceSpec, CrudService, build_crud_router), scoping
  modules/<name>/         models · schemas · service · router (· repository)
                          auth tenants users roles permissions user_roles role_permissions
                          properties buildings floors rooms beds room_amenities health
  models.py               imports all models (Alembic + tests)
migrations/               Alembic: 0001 baseline (stamp), 0002 RLS lock-down
scripts/                  run.ps1 (Windows helper), contract/DB inspection/verification/test-data scripts
tests/                    pytest on in-memory SQLite
docs/database/EXISTING_SCHEMA.md
alembic.ini, pyproject.toml, uv.lock, requirements.txt, .python-version, .env.example
```

## Key design decisions

- **Existing schema, no rewrite.** The backend was written to match the database that the old backend already uses; migrations only stamped the baseline and locked down Supabase API access.
- **Exact v0.1.0 contract.** Paths, methods, parameter names and request bodies are identical, so the mobile app works against either backend.
- **Server-side tenant from the user, never the request body.** Cross-business ids answer 404 so they cannot be probed.
- **Roles re-read from the database on every request.** Deactivating a user or changing a role takes effect immediately.
- **Soft delete everywhere,** with delete refused (409) while active children exist.
- **Separate navigation trees** in the app, and a capability map that mirrors (never exceeds) backend rules.
