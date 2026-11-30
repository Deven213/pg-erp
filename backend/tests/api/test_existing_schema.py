"""Behaviour that follows the existing Supabase schema: soft delete, partial unique indexes,
auth_sessions, required passwords, unique mobile numbers and the real role names."""

from sqlalchemy import select

from app.models import AuthSession, Building, Property, User
from tests.conftest import PASSWORD, auth, login, property_body


def _ok(res):
    assert res.status_code == 200, res.text
    return res.json()["data"]


def test_delete_is_soft_and_code_can_be_reused(app_client, world, db):
    h = auth(app_client, "owner.a@example.com")
    pid = _ok(app_client.post("/api/v1/properties", json=property_body(world.tenant_a.id), headers=h))["id"]
    _ok(app_client.delete(f"/api/v1/properties/{pid}", headers=h))
    row = db.scalars(select(Property).where(Property.property_code == "P-1")).one()
    db.refresh(row)
    assert row.is_deleted is True  # still in the database, history kept
    assert app_client.get("/api/v1/properties", headers=h).json()["data"] == []
    # The unique index only covers active rows, so the same code can be used again.
    _ok(app_client.post("/api/v1/properties", json=property_body(world.tenant_a.id), headers=h))


def test_delete_refused_while_children_are_active(app_client, world):
    h = auth(app_client, "owner.a@example.com")
    pid = _ok(app_client.post("/api/v1/properties", json=property_body(world.tenant_a.id), headers=h))["id"]
    bid = _ok(
        app_client.post(
            "/api/v1/buildings",
            json={"property_id": pid, "building_name": "A", "building_code": "A", "total_floors": 1},
            headers=h,
        )
    )["id"]
    res = app_client.delete(f"/api/v1/properties/{pid}", headers=h)
    assert res.status_code == 409 and res.json()["errorMessage"] == "Remove its buildings first."
    _ok(app_client.delete(f"/api/v1/buildings/{bid}", headers=h))
    _ok(app_client.delete(f"/api/v1/properties/{pid}", headers=h))


def test_children_of_deleted_parents_are_hidden(app_client, world, db):
    h = auth(app_client, "owner.a@example.com")
    pid = _ok(app_client.post("/api/v1/properties", json=property_body(world.tenant_a.id), headers=h))["id"]
    _ok(
        app_client.post(
            "/api/v1/buildings",
            json={"property_id": pid, "building_name": "A", "building_code": "A", "total_floors": 1},
            headers=h,
        )
    )
    prop = db.get(Property, __import__("uuid").UUID(pid))
    prop.is_deleted = True  # e.g. deleted by an earlier system
    db.commit()
    assert app_client.get("/api/v1/buildings", headers=h).json()["data"] == []
    assert db.scalars(select(Building)).first() is not None


def test_new_user_needs_password_and_unique_mobile(app_client, world):
    h = auth(app_client, "owner.a@example.com")
    base = {"tenant_id": str(world.tenant_a.id), "full_name": "Staff", "mobile_number": "9822222222"}
    res = app_client.post("/api/v1/users", json={**base, "email": "staff@example.com"}, headers=h)
    assert res.status_code == 422 and res.json()["errorMessage"] == "A password is required for a new user."
    _ok(app_client.post("/api/v1/users", json={**base, "email": "staff@example.com", "password": PASSWORD}, headers=h))
    dup = app_client.post("/api/v1/users", json={**base, "email": "other@example.com", "password": PASSWORD}, headers=h)
    assert dup.status_code == 409 and dup.json()["errorMessage"] == "A user with this mobile number already exists."


def test_deleted_user_cannot_sign_in_and_sessions_end(app_client, world, db):
    staff = {
        "tenant_id": str(world.tenant_a.id),
        "full_name": "Temp",
        "email": "temp@example.com",
        "mobile_number": "9833333333",
        "password": PASSWORD,
    }
    h = auth(app_client, "owner.a@example.com")
    uid = _ok(app_client.post("/api/v1/users", json=staff, headers=h))["id"]
    refresh = login(app_client, "temp@example.com").json()["data"]["refresh_token"]
    _ok(app_client.delete(f"/api/v1/users/{uid}", headers=h))
    assert login(app_client, "temp@example.com").status_code == 401
    assert app_client.post("/api/v1/auth/refresh", json={"refresh_token": refresh}).status_code == 401


def test_login_uses_auth_sessions_and_records_last_login(app_client, world, db):
    res = app_client.post(
        "/api/v1/auth/login",
        json={"email": "owner.a@example.com", "password": PASSWORD},
        headers={"User-Agent": "PG-ERP-Test/1.0"},
    )
    assert res.status_code == 200
    session = db.scalars(select(AuthSession).where(AuthSession.user_id == world.owner_a.id)).one()
    assert len(session.refresh_token_hash) == 64 and session.device_info == "PG-ERP-Test/1.0"
    db.refresh(world.owner_a)
    assert db.get(User, world.owner_a.id).last_login_at is not None


def test_manager_can_manage_but_accountant_cannot(app_client, world, db):
    h = auth(app_client, "owner.a@example.com")
    for email, role, mobile in (
        ("mgr@example.com", "manager", "9844444444"),
        ("acc@example.com", "accountant", "9855555555"),
    ):
        uid = _ok(
            app_client.post(
                "/api/v1/users",
                json={
                    "tenant_id": str(world.tenant_a.id),
                    "full_name": role,
                    "email": email,
                    "mobile_number": mobile,
                    "password": PASSWORD,
                },
                headers=h,
            )
        )["id"]
        _ok(
            app_client.post(
                "/api/v1/user-roles",
                json={"user_id": uid, "role_id": str(world.roles[role].id), "tenant_id": str(world.tenant_a.id)},
                headers=h,
            )
        )
    assert app_client.get("/api/v1/properties", headers=auth(app_client, "mgr@example.com")).status_code == 200
    assert app_client.get("/api/v1/properties", headers=auth(app_client, "acc@example.com")).status_code == 403
