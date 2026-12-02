"""Write test against the configured database (Supabase) that can never leave data behind.

Everything runs inside ONE outer database transaction that is ROLLED BACK at the end:
  - creates a clearly named test business ("ZZ INTEGRATION TEST <id>") plus a second one for isolation,
    a test owner for each (using the existing 'owner' role), then through the real HTTP API:
    login → create property → read (list + ?id=) → update → delete, and cross-business access attempts;
  - the app's own commits become savepoints inside the outer transaction;
  - finally the outer transaction is rolled back and row counts are compared with the start.
Real records are only ever read (to find the 'owner' role); none are modified.
Prints statuses and counts only — no credentials, emails or personal data.

    scripts/run.ps1 write-test
"""

import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.database import get_db, get_engine  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Base, Role, Tenant, User, UserRole  # noqa: E402

TAG = f"ZZ INTEGRATION TEST {uuid.uuid4().hex[:8]}"
PW = "Integration-Test-" + uuid.uuid4().hex


def counts(conn) -> dict[str, int]:
    return {
        t.name: conn.execute(text(f'SELECT count(*) FROM "{t.name}"')).scalar()  # noqa: S608
        for t in Base.metadata.sorted_tables
    }


def main() -> int:
    engine = get_engine()
    results: list[tuple[str, bool]] = []

    def check(label: str, ok: bool) -> None:
        results.append((label, ok))
        print(f"   {'PASS' if ok else 'FAIL'}  {label}")

    with engine.connect() as conn:
        before = counts(conn)
        conn.commit()
        outer = conn.begin()  # everything below lives inside this transaction
        try:
            seed = Session(bind=conn, join_transaction_mode="create_savepoint")
            owner_role = seed.scalars(select(Role).where(Role.name == "owner", Role.is_deleted.is_(False))).one()
            users = {}
            for key in ("a", "b"):
                t = Tenant(
                    business_name=f"{TAG} {key.upper()}",
                    owner_name="Integration Test",
                    email=f"it-{key}@example.invalid",
                )
                seed.add(t)
                seed.flush()
                u = User(
                    tenant_id=t.id,
                    full_name=f"{TAG} owner {key}",
                    email=f"{TAG.replace(' ', '-').lower()}-{key}@example.invalid",
                    mobile_number=f"0{uuid.uuid4().int % 10**9:09d}",
                    password_hash=hash_password(PW),
                )
                seed.add(u)
                seed.flush()
                seed.add(UserRole(user_id=u.id, role_id=owner_role.id, tenant_id=t.id))
                users[key] = (t, u)
            seed.commit()  # → savepoint release only; outer transaction still open

            app = create_app()

            def db_in_outer_transaction():
                s = Session(bind=conn, join_transaction_mode="create_savepoint")
                try:
                    yield s
                finally:
                    s.close()

            app.dependency_overrides[get_db] = db_in_outer_transaction
            print(f"Write test inside a transaction that will be rolled back ({TAG}):")
            with TestClient(app) as c:

                def login(key):
                    r = c.post("/api/v1/auth/login", json={"email": users[key][1].email, "password": PW})
                    return (
                        {"Authorization": f"Bearer {r.json()['data']['access_token']}"}
                        if r.status_code == 200
                        else None
                    )

                ha, hb = login("a"), login("b")
                check("login as test owners (writes auth_sessions)", bool(ha and hb))
                body = {
                    "tenant_id": str(users["a"][0].id),
                    "property_name": f"{TAG} property",
                    "property_code": "ZZ-IT-1",
                    "address": "Test only — rolled back",
                    "city": "Testcity",
                    "state": "Gujarat",
                    "pincode": "390001",
                    "property_type": "Boys PG",
                }
                r = c.post("/api/v1/properties", json=body, headers=ha)
                check("CREATE property", r.status_code == 200)
                pid = r.json()["data"]["id"]
                check("READ list", any(p["id"] == pid for p in c.get("/api/v1/properties", headers=ha).json()["data"]))
                check(
                    "READ ?id=",
                    c.get(f"/api/v1/properties?id={pid}", headers=ha).json()["data"]["property_code"] == "ZZ-IT-1",
                )
                r = c.post("/api/v1/properties", json={**body, "id": pid, "city": "Updated City"}, headers=ha)
                check("UPDATE", r.status_code == 200 and r.json()["data"]["city"] == "Updated City")
                r = c.post(
                    "/api/v1/buildings",
                    json={"property_id": pid, "building_name": "IT", "building_code": "IT", "total_floors": 1},
                    headers=ha,
                )
                bid = r.json()["data"]["id"]
                check("CREATE child building", r.status_code == 200)
                check(
                    "DELETE blocked while child exists (409)",
                    c.delete(f"/api/v1/properties/{pid}", headers=ha).status_code == 409,
                )
                check(
                    "duplicate code rejected (409)",
                    c.post("/api/v1/properties", json=body, headers=ha).status_code == 409,
                )
                check("session still usable after errors", c.get("/api/v1/properties", headers=ha).status_code == 200)
                check(
                    "ISOLATION: other business list hides it",
                    all(p["id"] != pid for p in c.get("/api/v1/properties", headers=hb).json()["data"]),
                )
                check(
                    "ISOLATION: other business ?id= → 404",
                    c.get(f"/api/v1/properties?id={pid}", headers=hb).status_code == 404,
                )
                check(
                    "ISOLATION: other business update → 404",
                    c.post("/api/v1/properties", json={**body, "id": pid}, headers=hb).status_code == 404,
                )
                check(
                    "ISOLATION: other business delete → 404",
                    c.delete(f"/api/v1/properties/{pid}", headers=hb).status_code == 404,
                )
                check(
                    "ISOLATION: create in other business → 403",
                    c.post("/api/v1/properties", json={**body, "property_code": "X"}, headers=hb).status_code == 403,
                )
                check(
                    "ISOLATION: child under other's property → 404",
                    c.post(
                        "/api/v1/buildings",
                        json={"property_id": pid, "building_name": "X", "building_code": "X", "total_floors": 1},
                        headers=hb,
                    ).status_code
                    == 404,
                )
                check("DELETE building", c.delete(f"/api/v1/buildings/{bid}", headers=ha).status_code == 200)
                check("DELETE property (soft)", c.delete(f"/api/v1/properties/{pid}", headers=ha).status_code == 200)
                check("deleted property hidden", c.get(f"/api/v1/properties?id={pid}", headers=ha).status_code == 404)
                check("no token → 401", c.get("/api/v1/properties").status_code == 401)
        finally:
            outer.rollback()
            print("   Outer transaction ROLLED BACK.")
        after = counts(conn)
        conn.commit()

    unchanged = before == after
    print(f"Row counts identical to the start (nothing persisted): {unchanged}")
    if not unchanged:
        for t in before:
            if before[t] != after.get(t):
                print(f"   {t}: before {before[t]} after {after.get(t)}")
    failed = [label for label, ok in results if not ok]
    print("RESULT:", "all checks passed" if not failed and unchanged else f"{len(failed)} failed: {failed}")
    return 0 if not failed and unchanged else 1


if __name__ == "__main__":
    raise SystemExit(main())
