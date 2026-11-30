"""READ-ONLY inspection of the configured PostgreSQL (Supabase) database.

- Opens the session in READ ONLY mode: no INSERT/UPDATE/DELETE/DDL is possible.
- Never prints the host, user, password or connection string.
- Writes the schema to docs/database/EXISTING_SCHEMA.md (no credentials) and compares it with this backend's models.

    scripts/run.ps1 inspect-db
"""

import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from app.core.config import get_settings  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "docs" / "database" / "EXISTING_SCHEMA.md"
SYSTEM_SCHEMAS = (
    "pg_catalog",
    "information_schema",
    "pg_toast",
    "auth",
    "storage",
    "realtime",
    "supabase_functions",
    "supabase_migrations",
    "extensions",
    "graphql",
    "graphql_public",
    "net",
    "pgsodium",
    "pgsodium_masks",
    "vault",
    "pgbouncer",
    "cron",
)


def main() -> int:
    settings = get_settings()
    missing = [
        n
        for n, v in [
            ("DB_HOST", settings.db_host),
            ("DB_USER", settings.db_user),
            ("DB_PASSWORD", settings.db_password.get_secret_value()),
        ]
        if not v
    ]
    if missing and not settings.database_url_override:
        print(f"Database not configured. Missing in .env: {', '.join(missing)}")
        return 2

    from app.core.database import get_engine

    engine = get_engine()
    with engine.connect() as conn:
        conn.execute(text("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"))
        conn.commit()
        info = conn.execute(
            text("SELECT current_database(), current_setting('server_version'), current_setting('ssl', true)")
        ).one()
        ssl_in_use = conn.execute(text("SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()")).scalar()
        read_only = conn.execute(text("SHOW transaction_read_only")).scalar()
        schemas = [
            r[0]
            for r in conn.execute(
                text(
                    "SELECT schema_name FROM information_schema.schemata "
                    "WHERE schema_name NOT LIKE 'pg_%' ORDER BY schema_name"
                )
            )
        ]
        user_schemas = [s for s in schemas if s not in SYSTEM_SCHEMAS]
        tables = conn.execute(
            text(
                """
                SELECT n.nspname, c.relname, c.reltuples::bigint, c.relrowsecurity
                FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE c.relkind IN ('r','p') AND n.nspname = ANY(:schemas)
                ORDER BY n.nspname, c.relname
                """
            ),
            {"schemas": user_schemas},
        ).all()
        counts = {}
        for schema, name, _est, _rls in tables:
            counts[(schema, name)] = conn.execute(text(f'SELECT count(*) FROM "{schema}"."{name}"')).scalar()  # noqa: S608
        columns = defaultdict(list)
        for r in conn.execute(
            text(
                """
                SELECT table_schema, table_name, column_name, data_type, character_maximum_length,
                       is_nullable, column_default
                FROM information_schema.columns WHERE table_schema = ANY(:schemas)
                ORDER BY table_schema, table_name, ordinal_position
                """
            ),
            {"schemas": user_schemas},
        ):
            columns[(r[0], r[1])].append(r[2:])
        constraints = defaultdict(list)
        for r in conn.execute(
            text(
                """
                SELECT n.nspname, cl.relname, con.conname, con.contype, pg_get_constraintdef(con.oid)
                FROM pg_constraint con JOIN pg_class cl ON cl.oid = con.conrelid
                JOIN pg_namespace n ON n.oid = cl.relnamespace
                WHERE n.nspname = ANY(:schemas) ORDER BY 1, 2, 4, 3
                """
            ),
            {"schemas": user_schemas},
        ):
            constraints[(r[0], r[1])].append(r[2:])
        indexes = defaultdict(list)
        for r in conn.execute(
            text(
                "SELECT schemaname, tablename, indexname, indexdef FROM pg_indexes "
                "WHERE schemaname = ANY(:schemas) ORDER BY 1, 2, 3"
            ),
            {"schemas": user_schemas},
        ):
            indexes[(r[0], r[1])].append(r[2:])
        auth_users = None
        if "auth" in schemas:
            try:
                auth_users = conn.execute(text("SELECT count(*) FROM auth.users")).scalar()
            except Exception:
                auth_users = "not readable"

    # ---- Report (no credentials) ----
    lines = [
        "# Existing database schema (read-only inspection)",
        "",
        f"Generated: {datetime.now(UTC):%Y-%m-%d %H:%M UTC} by `scripts/inspect_db.py`; connection details omitted.",
        "",
        f"- Database name: `{info[0]}` · PostgreSQL {info[1]}",
        f"- SSL in use on this connection: **{ssl_in_use}** · session read-only: **{read_only}**",
        f"- Schemas (non-system): {', '.join(user_schemas) or '(none)'}",
        f"- Supabase Auth users (auth.users): {auth_users if auth_users is not None else 'no auth schema'}",
        f"- Tables found: **{len(tables)}**",
        "",
        "| Schema | Table | Rows | RLS |",
        "|---|---|---|---|",
    ]
    for schema, name, _est, rls in tables:
        lines.append(f"| {schema} | {name} | {counts[(schema, name)]} | {'on' if rls else 'off'} |")
    for schema, name, _est, _rls in tables:
        key = (schema, name)
        lines += ["", f"## {schema}.{name}", "", "| Column | Type | Null | Default |", "|---|---|---|---|"]
        for col, dtype, maxlen, nullable, default in columns[key]:
            t = f"{dtype}({maxlen})" if maxlen else dtype
            lines.append(f"| {col} | {t} | {nullable} | {default or ''} |")
        if constraints[key]:
            lines += ["", "Constraints:"] + [f"- `{n}` ({t}): {d}" for n, t, d in constraints[key]]
        if indexes[key]:
            lines += ["", "Indexes:"] + [f"- `{n}`: {d}" for n, d in indexes[key]]

    lines += ["", "## Comparison with backend models (app/models.py)", ""]
    lines += compare_with_models({(s, t): columns[(s, t)] for s, t, _e, _r in tables})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"Connected (read-only={read_only}, ssl={ssl_in_use}). Database: {info[0]}, PostgreSQL {info[1]}.")
    print(f"Tables: {len(tables)} · rows total: {sum(counts.values())}. Report: {OUT}")
    return 0


def compare_with_models(found: dict) -> list[str]:
    from app.models import Base

    out: list[str] = []
    public = {t: cols for (s, t), cols in found.items() if s == "public"}
    for table in Base.metadata.sorted_tables:
        if table.name not in public:
            out.append(f"- **Missing table** `{table.name}` (needed by the backend)")
            continue
        db_cols = {c[0]: c for c in public[table.name]}
        for col in table.columns:
            if col.name not in db_cols:
                out.append(f"- `{table.name}.{col.name}`: **missing column** (backend expects {col.type})")
            elif not col.nullable and db_cols[col.name][3] == "YES":
                out.append(f"- `{table.name}.{col.name}`: nullable in DB, required in backend")
        extra = set(db_cols) - {c.name for c in table.columns}
        if extra:
            out.append(f"- `{table.name}`: extra DB columns not used by the backend: {', '.join(sorted(extra))}")
    unused = sorted(set(public) - {t.name for t in Base.metadata.sorted_tables} - {"alembic_version"})
    if unused:
        out.append(f"- Tables in DB not used by the backend yet: {', '.join(unused)}")
    return out or ["- No differences found."]


if __name__ == "__main__":
    raise SystemExit(main())
