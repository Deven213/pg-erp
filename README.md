# PG ERP

Management software for Indian Paying-Guest (PG) accommodation businesses: a React Native (Expo) mobile app and a FastAPI backend on Supabase PostgreSQL.

**New developer? Start with [PG_ERP_DEVELOPER_HANDOVER.md](PG_ERP_DEVELOPER_HANDOVER.md).**

| Folder | What |
|---|---|
| [`mobile/`](mobile/) | Expo SDK 58 / React Native app (owner, manager and resident apps) |
| [`backend/`](backend/) | New modular FastAPI backend implementing the v0.1.0 API contract |
| [`docs/`](docs/) | API contract (`openapi-v0.1.0.json`) and reference documentation |
| [`render.yaml`](render.yaml) | Render Blueprint for the new backend |
| `prototype/`, `share/`, `pg-erp-wireframes.html` | Approved UI wireframes (static HTML) |

## Quick start

Backend (Python 3.12 + [uv](https://docs.astral.sh/uv/)):

```powershell
cd backend
uv sync --python 3.12
uv run pytest
```

Mobile (Node LTS):

```powershell
cd mobile
npm ci
npm run verify
npx expo start
```

Before `npx expo start`, create `mobile/.env.development.local` as described in the handover (section E.2). Running the backend against the database needs credentials from the project owner (section C.4).

## Environments

| | URL |
|---|---|
| New backend (staging, this repo) | https://pg-erp-api-v2.onrender.com (`/docs` for Swagger) |
| Old backend (production, separate codebase) | https://pg-erp.onrender.com |

## Documentation

- [Developer handover](PG_ERP_DEVELOPER_HANDOVER.md): setup, codebase, roles, deployment, testing, rules
- [Architecture](docs/ARCHITECTURE.md)
- [API and database](docs/API_AND_DATABASE.md)
- [Deployment](docs/DEPLOYMENT.md)
- [Development guidelines](docs/DEVELOPMENT_GUIDELINES.md)
