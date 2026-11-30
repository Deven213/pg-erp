"""Security: block Supabase's public Data API (PostgREST) from the PG ERP tables.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-01

WHY: inspection found Row Level Security OFF on all 13 public tables while the `anon` and `authenticated`
roles hold privileges on them. Anyone with the project's anon key could read or change every row through
Supabase's REST API — including users.password_hash. The mobile app never uses that API (it talks to the
FastAPI backend only), so the fix is to close it:
  - enable RLS with NO policies (denies anon/authenticated by default), and
  - revoke their table privileges (defence in depth).

SAFETY: no data is read, changed or deleted. The backend's database user has BYPASSRLS (verified), so the
API keeps working. CHECK FIRST: if the old Render backend connects as `anon`/`authenticated` (e.g. through the
supabase-py client) it would lose access — confirm it uses a Postgres connection (DB_* variables) before applying.

ROLLBACK: `alembic downgrade 0001` restores the previous state exactly.
NOT APPLIED. Review the SQL with: scripts/run.ps1 alembic upgrade 0001:0002 --sql
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = (
    "tenants",
    "users",
    "roles",
    "permissions",
    "user_roles",
    "role_permissions",
    "auth_sessions",
    "properties",
    "buildings",
    "floors",
    "rooms",
    "beds",
    "room_amenities",
)


def upgrade() -> None:
    for table in TABLES:
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON TABLE public.{table} FROM anon, authenticated")


def downgrade() -> None:
    for table in TABLES:
        op.execute(f"GRANT ALL ON TABLE public.{table} TO anon, authenticated")
        op.execute(f"ALTER TABLE public.{table} DISABLE ROW LEVEL SECURITY")
