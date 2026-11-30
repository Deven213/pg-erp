"""READ-ONLY verification against the configured database (Supabase).

1. Every ORM model is SELECTed with all its columns inside a READ ONLY transaction (proves the mapping).
2. The tenant-scoped list query for each resource runs as the existing users would see it (counts only).
3. Through the real HTTP app: /health/database and a login with a made-up account (must be 401; nothing is written).
Prints counts and statuses only — no names, emails, hashes or connection details.

    scripts/run.ps1 verify-readonly
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import event, select, text  # noqa: E402

from app.common.crud import CrudService  # noqa: E402
from app.core.database import get_engine, get_session_factory  # noqa: E402
from app.core.permissions import Principal, normalise_role  # noqa: E402
from app.models import Base  # noqa: E402
from app.modules.users.models import User  # noqa: E402
from app.modules.users.repository import UserRepository  # noqa: E402

RESOURCE_SPECS = [
    "tenants",
    "users",
    "roles",
    "permissions",
    "user_roles",
    "role_permissions",
    "properties",
    "buildings",
    "floors",
    "rooms",
    "beds",
    "room_amenities",
]


@event.listens_for(get_engine(), "begin")
def _read_only(conn):
    """Every transaction this script opens is READ ONLY: the database itself refuses any write."""
    conn.exec_driver_sql("SET TRANSACTION READ ONLY")


def main() -> int:
    failures = 0
    session = get_session_factory()()
    try:
        print("1) Model mapping (SELECT all mapped columns):")
        for table in Base.metadata.sorted_tables:
            mapper = next(m for m in Base.registry.mappers if m.local_table is table)
            rows = session.scalars(select(mapper.class_).limit(5)).all()
            total = session.execute(text(f'SELECT count(*) FROM "{table.name}"')).scalar()  # noqa: S608
            print(f"   OK  {table.name:<17} {total} rows (read {len(rows)})")

        print("2) Scoped list queries as each existing user:")
        users = session.scalars(select(User).where(User.is_deleted.is_(False))).all()
        import importlib

        for user in users:
            roles = frozenset(normalise_role(r) for r in UserRepository(session).role_names(user.id))
            p = Principal(user_id=user.id, tenant_id=user.tenant_id, roles=roles)
            counts = []
            for name in RESOURCE_SPECS:
                spec = importlib.import_module(f"app.modules.{name}.service").SPEC
                counts.append(f"{name}={len(CrudService(spec, session, p).list())}")
            print(f"   user with roles {sorted(roles)}: " + ", ".join(counts))
        session.rollback()
    except Exception as exc:
        failures += 1
        print(f"   FAILED: {type(exc).__name__}: {str(exc).splitlines()[0][:200]}")
    finally:
        session.close()

    print("3) Through the HTTP app:")
    from app.main import create_app

    with TestClient(create_app()) as client:
        r = client.get("/health/database")
        print(f"   GET /health/database -> {r.status_code} {r.json()['message']}")
        failures += r.status_code != 200
        r = client.post("/api/v1/auth/login", json={"email": "no-such-user@example.invalid", "password": "x" * 12})
        print(f"   POST /auth/login (made-up account) -> {r.status_code} {r.json()['errorMessage']}")
        failures += r.status_code != 401
        r = client.get("/api/v1/properties")
        print(f"   GET /properties without token -> {r.status_code} {r.json()['message']}")
        failures += r.status_code != 401
    print("RESULT:", "all checks passed" if not failures else f"{failures} check(s) failed")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
