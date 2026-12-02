"""Clearly labelled DEVELOPMENT test accounts for end-to-end and phone testing.

    python scripts/dev_test_accounts.py create    # adds 2 test businesses + 4 test users (existing roles)
    python scripts/dev_test_accounts.py status    # counts the test records (read-only)
    python scripts/dev_test_accounts.py cleanup   # permanently removes ONLY records belonging to the test businesses

Every test business name starts with TAG. Nothing else is ever modified or deleted: cleanup selects rows by the
test businesses' ids (and their users/properties), checks every row it will delete belongs to them, and runs in one
transaction. Passwords are random and written only to reports/local/dev-test-accounts.txt (git-ignored).
"""

import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import delete, func, select  # noqa: E402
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


def test_tenant_ids(db: Session) -> list:
    return list(db.scalars(select(Tenant.id).where(Tenant.business_name.like(f"{TAG}%"))))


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


def cleanup() -> int:
    with Session(get_engine()) as db:
        tids = test_tenant_ids(db)
        if not tids:
            print("No test businesses found. Nothing to remove.")
            return 0
        uids = list(db.scalars(select(User.id).where(User.tenant_id.in_(tids))))
        pids = list(db.scalars(select(Property.id).where(Property.tenant_id.in_(tids))))
        bids = list(db.scalars(select(Building.id).where(Building.property_id.in_(pids)))) if pids else []
        fids = list(db.scalars(select(Floor.id).where(Floor.building_id.in_(bids)))) if bids else []
        rids = list(db.scalars(select(Room.id).where(Room.floor_id.in_(fids)))) if fids else []
        counts = {}
        for name, stmt in (
            ("beds", delete(Bed).where(Bed.room_id.in_(rids))),
            ("room_amenities", delete(RoomAmenity).where(RoomAmenity.room_id.in_(rids))),
            ("rooms", delete(Room).where(Room.id.in_(rids))),
            ("floors", delete(Floor).where(Floor.id.in_(fids))),
            ("buildings", delete(Building).where(Building.id.in_(bids))),
            ("properties", delete(Property).where(Property.id.in_(pids))),
            ("auth_sessions", delete(AuthSession).where(AuthSession.user_id.in_(uids))),
            ("user_roles", delete(UserRole).where(UserRole.tenant_id.in_(tids))),
            ("users", delete(User).where(User.id.in_(uids))),
            ("tenants", delete(Tenant).where(Tenant.id.in_(tids), Tenant.business_name.like(f"{TAG}%"))),
        ):
            counts[name] = db.execute(stmt).rowcount
        db.commit()
    print("Removed test records only:", ", ".join(f"{k}={v}" for k, v in counts.items()))
    return 0


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "status"
    raise SystemExit({"create": create, "status": status, "cleanup": cleanup}.get(command, status)())
