"""Clearly labelled DEVELOPMENT test accounts for end-to-end and phone testing.

    python scripts/dev_test_accounts.py create    # adds 2 test businesses + 4 test users (existing roles)
    python scripts/dev_test_accounts.py status    # counts the test records (read-only)
    python scripts/dev_test_accounts.py plan      # READ-ONLY: exact deletion list + approval fingerprint
    python scripts/dev_test_accounts.py cleanup <fingerprint>  # deletes exactly that list, or refuses

Every test business name starts with TAG. Nothing else is ever modified or deleted: cleanup selects rows by the
test businesses' ids (and their users/properties), checks every row it will delete belongs to them, and runs in one
transaction. Passwords are random and written only to reports/local/dev-test-accounts.txt (git-ignored).
"""

import hashlib
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import delete, func, select, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.database import get_engine  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models import (  # noqa: E402
    AuthSession,
    Bed,
    Building,
    Floor,
    Property,
    Role,
    Room,
    RoomAmenity,
    Tenant,
    User,
    UserRole,
)

TAG = "ZZ DEV TEST"
OUT = ROOT / "reports" / "local" / "dev-test-accounts.txt"
ACCOUNTS = [  # (key, business, role, email, mobile)
    ("owner_a", "A", "owner", "devtest.owner.a@example.com", "9990000101"),
    ("manager_a", "A", "manager", "devtest.manager.a@example.com", "9990000102"),
    ("accountant_a", "A", "accountant", "devtest.accountant.a@example.com", "9990000103"),
    ("owner_b", "B", "owner", "devtest.owner.b@example.com", "9990000201"),
]


TEST_BUSINESS_EMAILS = ("devtest.business.a@example.com", "devtest.business.b@example.com")
TEST_USER_EMAILS = tuple(a[3] for a in ACCOUNTS)


def test_tenant_ids(db: Session) -> list:
    """A test business must match BOTH the 'ZZ DEV TEST' name prefix and one of the dedicated test emails."""
    stmt = select(Tenant.id).where(Tenant.business_name.startswith(TAG), Tenant.email.in_(TEST_BUSINESS_EMAILS))
    return list(db.scalars(stmt))


def create() -> int:
    with Session(get_engine()) as db:
        if test_tenant_ids(db):
            print("Test businesses already exist. Run 'status', or 'cleanup' first.")
            return 1
        emails = [a[3] for a in ACCOUNTS]
        mobiles = [a[4] for a in ACCOUNTS]
        clash = db.scalar(
            select(func.count()).select_from(User).where((User.email.in_(emails)) | (User.mobile_number.in_(mobiles)))
        )
        if clash:
            print("A test email or mobile number is already used by an existing user. Nothing created.")
            return 1
        roles = {r.name: r for r in db.scalars(select(Role).where(Role.is_deleted.is_(False)))}
        missing = {"owner", "manager", "accountant"} - roles.keys()
        if missing:
            print(f"Required roles missing: {missing}. Nothing created.")
            return 1
        tenants = {}
        for key in ("A", "B"):
            t = Tenant(
                business_name=f"{TAG} – Business {key}",
                owner_name=f"Dev Test Owner {key}",
                email=f"devtest.business.{key.lower()}@example.com",
            )
            db.add(t)
            tenants[key] = t
        db.flush()
        lines = [
            "PG ERP development test accounts (backend: https://pg-erp-api-v2.onrender.com)",
            "Test data only. Remove with: python scripts/dev_test_accounts.py cleanup",
            "",
        ]
        for key, biz, role, email, mobile in ACCOUNTS:
            password = "Dev-" + secrets.token_urlsafe(12)
            u = User(
                tenant_id=tenants[biz].id,
                full_name=f"Dev Test {role.title()} {biz}",
                email=email,
                mobile_number=mobile,
                password_hash=hash_password(password),
                is_verified=True,
            )
            db.add(u)
            db.flush()
            db.add(UserRole(user_id=u.id, role_id=roles[role].id, tenant_id=tenants[biz].id))
            lines.append(f"{key:<13} business {biz}  role {role:<11} email {email:<36} password {password}")
        db.commit()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Created 2 test businesses and {len(ACCOUNTS)} test users. Credentials: {OUT}")
    return 0


def status() -> int:
    with Session(get_engine()) as db:
        db.connection().exec_driver_sql("SET TRANSACTION READ ONLY")
        tids = test_tenant_ids(db)
        users = db.scalar(select(func.count()).select_from(User).where(User.tenant_id.in_(tids))) if tids else 0
        props = db.scalar(select(func.count()).select_from(Property).where(Property.tenant_id.in_(tids))) if tids else 0
        print(f"test businesses: {len(tids)}, test users: {users}, test properties (incl. soft-deleted): {props}")
    return 0


# Deletion order respects foreign keys (children first).
ORDER = (
    "beds",
    "room_amenities",
    "rooms",
    "floors",
    "buildings",
    "properties",
    "auth_sessions",
    "user_roles",
    "users",
    "tenants",
)
MODELS = {
    "beds": Bed,
    "room_amenities": RoomAmenity,
    "rooms": Room,
    "floors": Floor,
    "buildings": Building,
    "properties": Property,
    "auth_sessions": AuthSession,
    "user_roles": UserRole,
    "users": User,
    "tenants": Tenant,
}


def collect_plan(db: Session) -> dict[str, list]:
    """Exact rows (by id) that cleanup would delete. Read-only."""
    tids = test_tenant_ids(db)
    uids = list(db.scalars(select(User.id).where(User.tenant_id.in_(tids)))) if tids else []
    pids = list(db.scalars(select(Property.id).where(Property.tenant_id.in_(tids)))) if tids else []
    bids = list(db.scalars(select(Building.id).where(Building.property_id.in_(pids)))) if pids else []
    fids = list(db.scalars(select(Floor.id).where(Floor.building_id.in_(bids)))) if bids else []
    rids = list(db.scalars(select(Room.id).where(Room.floor_id.in_(fids)))) if fids else []
    return {
        "beds": list(db.scalars(select(Bed.id).where(Bed.room_id.in_(rids)))) if rids else [],
        "room_amenities": list(db.scalars(select(RoomAmenity.id).where(RoomAmenity.room_id.in_(rids)))) if rids else [],
        "rooms": rids,
        "floors": fids,
        "buildings": bids,
        "properties": pids,
        "auth_sessions": list(db.scalars(select(AuthSession.id).where(AuthSession.user_id.in_(uids)))) if uids else [],
        "user_roles": list(
            db.scalars(select(UserRole.id).where(UserRole.tenant_id.in_(tids), UserRole.user_id.in_(uids)))
        )
        if uids
        else [],
        "users": uids,
        "tenants": tids,
    }


def fingerprint(plan: dict[str, list]) -> str:
    ids = sorted(f"{t}:{i}" for t, rows in plan.items() for i in rows)
    return hashlib.sha256("\n".join(ids).encode()).hexdigest()[:16]


def safety_problems(db: Session, plan: dict[str, list]) -> list[str]:
    """Reasons the plan is unsafe. Empty list = only the known test data is included."""
    problems = []
    if len(plan["tenants"]) > len(TEST_BUSINESS_EMAILS):
        problems.append("more test businesses than expected")
    if plan["users"]:
        emails = set(db.scalars(select(User.email).where(User.id.in_(plan["users"]))))
        unexpected = emails - set(TEST_USER_EMAILS)
        if unexpected:
            problems.append(f"{len(unexpected)} user(s) outside the 4 known test emails")
    real_tenants = db.scalar(
        select(func.count()).select_from(Tenant).where(Tenant.id.not_in(plan["tenants"] or [None]))
    )
    real_users = db.scalar(select(func.count()).select_from(User).where(User.id.not_in(plan["users"] or [None])))
    if not real_tenants or not real_users:
        problems.append("the plan would leave no real business or user — refusing")
    return problems


def snapshot_real(db: Session, plan: dict[str, list]) -> tuple:
    """Fingerprint of everything that must NOT change: roles, permissions, and all non-test rows."""

    def rows(sql: str):
        return db.execute(text(sql)).all()

    keep_t = {str(t) for t in plan["tenants"]}
    keep_u = {str(u) for u in plan["users"]}
    tenants = [r for r in rows("SELECT id::text, md5(t::text) FROM tenants t ORDER BY id") if r[0] not in keep_t]
    users = [r for r in rows("SELECT id::text, md5(u::text) FROM users u ORDER BY id") if r[0] not in keep_u]
    sessions = [
        r for r in rows("SELECT user_id::text, md5(s::text) FROM auth_sessions s ORDER BY id") if r[0] not in keep_u
    ]
    user_roles = [
        r for r in rows("SELECT user_id::text, md5(x::text) FROM user_roles x ORDER BY id") if r[0] not in keep_u
    ]
    roles = rows("SELECT md5(string_agg(r::text, '|' ORDER BY id)) FROM roles r")
    perms = rows("SELECT md5(coalesce(string_agg(p::text, '|' ORDER BY id), '')) FROM permissions p")
    return (tuple(tenants), tuple(users), tuple(sessions), tuple(user_roles), tuple(roles), tuple(perms))


def plan_report() -> int:
    """READ-ONLY: prints exactly what cleanup would delete, the safety checks, and the approval fingerprint."""
    with Session(get_engine()) as db:
        db.connection().exec_driver_sql("SET TRANSACTION READ ONLY")
        plan = collect_plan(db)
        print("CLEANUP PLAN (read-only — nothing deleted)")
        print("\nBusinesses to delete:")
        for t in db.scalars(select(Tenant).where(Tenant.id.in_(plan["tenants"] or [None]))):
            print(f"   - {t.business_name}  <{t.email}>  status={t.status}  id={t.id}")
        print("\nUsers to delete:")
        for u in db.scalars(select(User).where(User.id.in_(plan["users"] or [None])).order_by(User.email)):
            roles = db.scalars(
                select(Role.name).join(UserRole, UserRole.role_id == Role.id).where(UserRole.user_id == u.id)
            ).all()
            print(f"   - {u.email:<36} roles={roles}  last_login={'yes' if u.last_login_at else 'never'}  id={u.id}")
        print("\nProperties to delete (including soft-deleted test properties):")
        props = db.scalars(
            select(Property).where(Property.id.in_(plan["properties"] or [None])).order_by(Property.created_at)
        )
        any_prop = False
        for p in props:
            any_prop = True
            print(f"   - {p.property_name} [{p.property_code}]  deleted_in_app={p.is_deleted}  id={p.id}")
        if not any_prop:
            print("   (none)")
        print("\nRow counts to delete, by table:")
        for name in ORDER:
            print(f"   {name:<15} {len(plan[name])}")
        print(f"   {'TOTAL':<15} {sum(len(v) for v in plan.values())}")
        print("\nWill NOT be touched: roles, permissions, role_permissions, and every row of your real business")
        real_t = db.scalar(select(func.count()).select_from(Tenant).where(Tenant.id.not_in(plan["tenants"] or [None])))
        real_u = db.scalar(select(func.count()).select_from(User).where(User.id.not_in(plan["users"] or [None])))
        real_s = db.scalar(
            select(func.count()).select_from(AuthSession).where(AuthSession.user_id.not_in(plan["users"] or [None]))
        )
        n_roles = db.scalar(select(func.count()).select_from(Role))
        print(f"   remaining after cleanup: businesses={real_t}, users={real_u}, sessions={real_s}, roles={n_roles}")
        problems = safety_problems(db, plan)
        print("\nSafety checks:", "PASSED" if not problems else "FAILED: " + "; ".join(problems))
        print(f"Approval fingerprint: {fingerprint(plan)}")
        print("To delete exactly this list: python scripts/dev_test_accounts.py cleanup <fingerprint>")
    return 0 if not problems else 1


def cleanup(approved: str | None) -> int:
    """Deletes exactly the approved plan, in one transaction. Aborts (rolls back) on any mismatch."""
    if not approved:
        print("Refusing: run 'plan' first and pass its approval fingerprint: cleanup <fingerprint>")
        return 2
    with Session(get_engine()) as db:
        plan = collect_plan(db)
        if not plan["tenants"]:
            print("No test businesses found. Nothing to remove.")
            return 0
        if fingerprint(plan) != approved:
            print("Refusing: the data changed since the approved plan (fingerprint mismatch). Run 'plan' again.")
            return 2
        problems = safety_problems(db, plan)
        if problems:
            print("Refusing: " + "; ".join(problems))
            return 2
        before = snapshot_real(db, plan)
        counts = {}
        for name in ORDER:
            ids = plan[name]
            model = MODELS[name]
            counts[name] = db.execute(delete(model).where(model.id.in_(ids))).rowcount if ids else 0
            if counts[name] != len(ids):
                db.rollback()
                print(f"Aborted and rolled back: {name} deleted {counts[name]}, expected {len(ids)}.")
                return 1
        if snapshot_real(db, plan) != before:
            db.rollback()
            print("Aborted and rolled back: real (non-test) data would have changed.")
            return 1
        db.commit()
    print("Removed exactly the approved test records:", ", ".join(f"{k}={v}" for k, v in counts.items()))
    return 0


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "status"
    arg = sys.argv[2] if len(sys.argv) > 2 else None
    actions = {"create": create, "status": status, "plan": plan_report, "cleanup": lambda: cleanup(arg)}
    raise SystemExit(actions.get(command, status)())
