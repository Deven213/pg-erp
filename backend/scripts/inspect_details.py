"""READ-ONLY: role names, role usage, password-hash scheme (prefix only) and soft-delete counts.
Prints no emails, names, hashes or connection details."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from app.core.database import get_engine  # noqa: E402


def scheme(h: str | None) -> str:
    if not h:
        return "empty"
    for prefix, name in (
        ("$argon2id$", "argon2id"),
        ("$argon2", "argon2"),
        ("$2b$", "bcrypt"),
        ("$2a$", "bcrypt"),
        ("$2y$", "bcrypt"),
        ("pbkdf2", "pbkdf2"),
        ("$pbkdf2", "pbkdf2"),
        ("scrypt", "scrypt"),
        ("$5$", "sha256-crypt"),
        ("$6$", "sha512-crypt"),
    ):
        if h.startswith(prefix):
            return name
    return f"unknown (length {len(h)})"


with get_engine().connect() as c:
    c.execute(text("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY"))
    c.commit()
    roles = c.execute(text("SELECT name, is_deleted FROM roles ORDER BY name")).all()
    print("roles:", [(r[0], "deleted" if r[1] else "active") for r in roles])
    used = c.execute(
        text(
            "SELECT r.name, count(*) FROM user_roles ur JOIN roles r ON r.id = ur.role_id "
            "WHERE ur.is_deleted = false GROUP BY r.name"
        )
    ).all()
    print("roles assigned to users:", used)
    users = c.execute(
        text("SELECT password_hash, is_active, is_verified, is_deleted, last_login_at IS NOT NULL FROM users")
    ).all()
    print(
        "users:",
        [
            {"hash": scheme(u[0]), "active": u[1], "verified": u[2], "deleted": u[3], "has_logged_in": u[4]}
            for u in users
        ],
    )
    print(
        "same tenant as role assignment:",
        c.execute(
            text(
                "SELECT count(*) FROM user_roles ur JOIN users u ON u.id = ur.user_id WHERE ur.tenant_id = u.tenant_id"
            )
        ).scalar(),
    )
    print("tenants:", c.execute(text("SELECT status, is_deleted FROM tenants")).all())
    sess = c.execute(
        text("SELECT length(refresh_token_hash), revoked_at IS NULL, expires_at > now() FROM auth_sessions")
    ).all()
    print("auth_sessions (hash length, not revoked, not expired):", sess)
    print(
        "RLS forced on any table:",
        c.execute(
            text(
                "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                "WHERE n.nspname='public' AND c.relkind='r' AND c.relforcerowsecurity"
            )
        ).scalar(),
    )
    print(
        "current role bypasses RLS:",
        c.execute(text("SELECT rolbypassrls FROM pg_roles WHERE rolname = current_user")).scalar(),
    )
    print(
        "API roles with table access (anon/authenticated):",
        c.execute(
            text(
                "SELECT grantee, count(DISTINCT table_name) FROM information_schema.role_table_grants "
                "WHERE table_schema='public' AND grantee IN ('anon','authenticated') GROUP BY grantee"
            )
        ).all(),
    )
