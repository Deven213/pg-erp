# Migrations

Empty on purpose. The first migration is written **after** the existing Supabase schema has been inspected
(`scripts/run.ps1 inspect-db`), so it adapts to existing tables instead of recreating them. No migration is applied
to Supabase without review of its SQL (`scripts/run.ps1 alembic upgrade head --sql`) and explicit approval.
