"""Security: block Supabase's public Data API (PostgREST) from the PG ERP tables.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-01

WHY (hardening): inspection found Row Level Security OFF on all 13 public tables, and the `anon` and
`authenticated` API roles still holding TRUNCATE, TRIGGER and REFERENCES on every table. They do NOT hold
SELECT/INSERT/UPDATE/DELETE, so rows were not readable through the Data API; but public roles should hold
nothing on these tables, and Supabase's security advisor flags tables without RLS. The mobile app never uses
the Data API (it talks to the FastAPI backend only), so:
  - enable RLS with NO policies (denies anon/authenticated by default if a grant is ever added), and
  - revoke all their table privileges.

SAFETY: no data is read, changed or deleted. The backend's database user has BYPASSRLS (verified), so the
API keeps working. The old Render backend cannot depend on anon/authenticated (they could not read rows).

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
    # Created by `alembic stamp`; Supabase's default privileges would otherwise expose it too.
    "alembic_version",
)


def upgrade() -> None:
    for table in TABLES:
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON TABLE public.{table} FROM anon, authenticated")


def downgrade() -> None:
    for table in TABLES:
        op.execute(f"GRANT ALL ON TABLE public.{table} TO anon, authenticated")
        op.execute(f"ALTER TABLE public.{table} DISABLE ROW LEVEL SECURITY")
