# PG ERP — Development Guidelines

The non-negotiable rules are in [PG_ERP_DEVELOPER_HANDOVER.md, section O](../PG_ERP_DEVELOPER_HANDOVER.md#o-development-rules). This page adds the working practices and step-by-step checklists. Mobile-specific coding rules: [mobile/AGENTS.md](../mobile/AGENTS.md).

## Git workflow

- `main` is the only long-lived branch. Work on `feature/<short-name>` or `fix/<short-name>` and open a pull request into `main`.
- Commit messages: `<area>: <what changed>` where area is `backend`, `mobile`, `docs`, `deploy` or `test` (matches the existing history, e.g. `backend: apply Supabase API lock-down (migration 0002)`).
- Before every commit: `git status` and `git diff --staged`. Nothing from `.env`, `.env.*` (except `.env.example`), `backend/reports/local/`, `.build-cache/`, `node_modules/`, `mobile/android/`.
- Before pushing: backend `uv run pytest` + `uv run ruff check app tests scripts` + `uv run ruff format --check app tests scripts`; mobile `npm run verify`.

## Secrets

- Only `.env.example` files with placeholder values are committed.
- Credentials are shared person-to-person through a password manager share with an expiry, never by chat, email, screenshot or Git.
- `EXPO_PUBLIC_*` values are bundled into the app and public; never put a secret there.
- Never log tokens, passwords or personal (KYC) data, in either app.
- If a secret is committed by mistake: tell the owner immediately so it can be rotated; removing the commit is not enough (the repository is public).

## Adding a feature

1. Agree the scope and the API shape with the owner. Check `mobile/src/constants/modules.ts` for what the module is missing.
2. Backend first (below), with tests.
3. Mobile service → feature hooks → screen → navigation (below), with tests.
4. Update `apiStatus` in `mobile/src/constants/modules.ts` and the docs (`docs/API_AND_DATABASE.md`, the handover's section L).

### Adding a database table

1. Model in `backend/app/modules/<name>/models.py` using the mixins in `app/common/models.py` (`IdMixin`, `SoftDeleteMixin`, timestamps); import it in `app/models.py`.
2. New Alembic migration in `backend/migrations/versions/` (`YYYYMMDD_NNNN_<description>.py`). In the same migration: `ENABLE ROW LEVEL SECURITY` on the table and `REVOKE ALL ... FROM anon, authenticated` (copy from `20261201_0002_lock_down_supabase_api_access.py`). Business tables need `tenant_id` or a parent that leads to one.
3. Review the SQL: `uv run alembic upgrade head --sql`.
4. **Ask the owner** before `uv run alembic upgrade head` (it changes the shared production database), then run `scripts/check_api_exposure.py`.

### Adding a backend endpoint

1. Create `backend/app/modules/<name>/` with `models.py`, `schemas.py`, `service.py`, `router.py` (and `repository.py` if needed).
2. For standard CRUD, define a `ResourceSpec` and use `build_crud_router` from `app/common/crud.py`. Set `read_dep`, `write_dep`, `delete_dep` explicitly (`get_principal`, `require_manager`, `require_super_admin` from `app/api/deps.py`).
3. Every query goes through `app/common/scoping.py` (`restrict`, `check_tenant_write`, `require_parent`). Never take `tenant_id` from the request body for authorization.
4. Raise errors from `app/core/exceptions.py` so the envelope and messages stay consistent.
5. Include the router in `app/api/v1/router.py`.
6. Tests in `backend/tests/api/`: success, 401 without token, 403 for a disallowed role, 404 for another business's record, 422 for bad input, 409 where relevant.
7. Run `scripts/compare_contract.py`: the 40 v0.1.0 operations must still show 0 differences. New endpoints appear as "additive"; never change an existing operation's path, parameters or body without agreeing a new contract version.

### Adding a mobile screen

1. Add the endpoint path to `src/api/endpoints.ts` and a service in `src/api/services/` (use `crud.ts` for standard resources). All HTTP goes through `apiRequest` in `src/api/client.ts`.
2. Parse responses in a contract module (like `features/properties/propertyContract.ts`); keep unknown shapes `unknown` until confirmed from a real response.
3. TanStack Query hooks in `src/features/<feature>/queries.ts`; invalidate on mutations.
4. Screen in `src/screens/<owner|resident>/...`, built from `src/components` and theme tokens; all text through i18n keys in `src/i18n/locales/en.json`.
5. Register the route in `src/navigation/types.ts` and the matching navigator.
6. Gate actions with `useCan('<capability>')`. Add a capability in `src/auth/capabilities.ts` only when the backend enforces the matching rule.
7. Tests next to the code in `__tests__/`; run `npm run verify`.
8. Add packages only with `npx expo install <package>`.

### Adding or changing a role

1. Backend first: role row (data change; owner approval), rules in `app/core/permissions.py` / `app/api/deps.py`, tests.
2. Mobile: map the role name in `src/auth/authContract.ts`, add grants in `src/auth/capabilities.ts`, route it in `RootNavigator.tsx`, update `src/auth/__tests__/roles.test.tsx`.
3. Unknown roles must keep landing on `UnsupportedRoleScreen`; never default an unknown role to owner.

## Testing practices

- Backend tests run on in-memory SQLite and must never need credentials.
- Scripts that write to the real database (`write_test_rollback.py`, `e2e_live.py`, `dev_test_accounts.py`) are run only with the owner's approval, and only with the labelled `ZZ DEV TEST` / `devtest.*@example.com` data.
- Report test results honestly: what you ran, at which commit, with the actual counts.

## Code style

- Backend: ruff (lint + format, line length and rules in `pyproject.toml`), type hints, small services.
- Mobile: TypeScript strict, ESLint (`eslint.config.js`), functional components, the `@/` import alias, theme tokens instead of literal colours.
