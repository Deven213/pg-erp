"""READ-ONLY: shows whether Supabase's public API roles (anon, authenticated) can reach the public tables.
Prints table names and yes/no only.

    scripts/run.ps1 check-exposure
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from app.core.database import get_engine  # noqa: E402

QUERY = """
SELECT c.relname,
       c.relrowsecurity,
       has_table_privilege('anon', c.oid, 'SELECT,INSERT,UPDATE,DELETE') AS anon_access,
       has_table_privilege('authenticated', c.oid, 'SELECT,INSERT,UPDATE,DELETE') AS auth_access
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'public' AND c.relkind = 'r'
ORDER BY c.relname
"""

with get_engine().connect() as conn:
    conn.execute(text("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"))
    conn.commit()
    rows = conn.execute(text(QUERY)).all()
    version = None
    if any(r[0] == "alembic_version" for r in rows):
        version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()

exposed = [r[0] for r in rows if (r[2] or r[3])]
no_rls = [r[0] for r in rows if not r[1]]
print(f"{'table':<18} RLS   anon  authenticated")
for name, rls, anon, auth in rows:
    print(f"{name:<18} {'on ' if rls else 'OFF'}   {'YES' if anon else 'no '}   {'YES' if auth else 'no'}")
print(f"alembic version: {version}")
print(f"RESULT: {len(no_rls)} table(s) without RLS, {len(exposed)} table(s) reachable by public API roles")
