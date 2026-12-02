"""Transactions and error handling: failed writes leave nothing behind, sessions recover after errors,
internal details never leak, and bad tokens are rejected."""

from datetime import UTC, datetime, timedelta

import jwt
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.config import get_settings
from app.models import Property, User
from tests.conftest import PASSWORD, auth, property_body


def _ok(res):
    assert res.status_code == 200, res.text
    return res.json()["data"]


def test_database_error_is_rolled_back_and_next_request_works(app_client, world, db):
    h = auth(app_client, "owner.a@example.com")
    _ok(app_client.post("/api/v1/properties", json=property_body(world.tenant_a.id), headers=h))
    dup = app_client.post("/api/v1/properties", json=property_body(world.tenant_a.id, property_name="Dup"), headers=h)
    assert dup.status_code == 409
    assert "INSERT" not in dup.text and "constraint" not in dup.text.lower()  # no SQL details leak
    assert db.scalar(select(func.count()).select_from(Property)) == 1  # nothing half-written
    # The failed transaction did not poison the connection.
    _ok(app_client.post("/api/v1/properties", json=property_body(world.tenant_a.id, code="P-2"), headers=h))


def test_rejected_update_leaves_record_unchanged(app_client, world, db):
    ha, hb = auth(app_client, "owner.a@example.com"), auth(app_client, "owner.b@example.com")
    a_prop = _ok(app_client.post("/api/v1/properties", json=property_body(world.tenant_a.id), headers=ha))
    b_prop = _ok(app_client.post("/api/v1/properties", json=property_body(world.tenant_b.id), headers=hb))
    bld = _ok(
        app_client.post(
            "/api/v1/buildings",
            json={"property_id": a_prop["id"], "building_name": "A", "building_code": "A", "total_floors": 1},
            headers=ha,
        )
    )
    # Owner A tries to move the building under Owner B's property: refused, building unchanged.
    moved = app_client.post("/api/v1/buildings", json={**bld, "property_id": b_prop["id"]}, headers=ha)
    assert moved.status_code == 404
    assert _ok(app_client.get(f"/api/v1/buildings?id={bld['id']}", headers=ha))["property_id"] == a_prop["id"]


def test_failed_user_create_writes_nothing(app_client, world, db):
    h = auth(app_client, "owner.a@example.com")
    before = db.scalar(select(func.count()).select_from(User))
    res = app_client.post(
        "/api/v1/users",
        json={
            "tenant_id": str(world.tenant_a.id),
            "full_name": "Copy",
            "email": "owner.a@example.com",  # already taken
            "mobile_number": "9866666666",
            "password": PASSWORD,
        },
        headers=h,
    )
    assert res.status_code == 409
    assert db.scalar(select(func.count()).select_from(User)) == before


def test_unexpected_errors_return_a_safe_500(world, monkeypatch):
    from app.main import create_app
    from app.modules.health import router as health

    def boom():
        raise RuntimeError("secret connection string postgres://user:pw@host")

    monkeypatch.setattr(health, "ping_database", boom)
    app = create_app()

    @app.get("/__boom")
    def _boom():
        boom()

    with TestClient(app, raise_server_exceptions=False) as client:
        res = client.get("/__boom")
    assert res.status_code == 500
    assert res.json() == {
        "success": False,
        "message": "Server error.",
        "errorMessage": "Something went wrong on our side. Please try again.",
        "data": None,
    }
    assert "secret" not in res.text and "postgres://" not in res.text


def test_database_outage_reports_503_without_details(app_client, monkeypatch):
    from app.modules.health import router as health

    monkeypatch.setattr(health, "ping_database", lambda: (_ for _ in ()).throw(ConnectionError("host=db password=x")))
    res = app_client.get("/health/database")
    assert res.status_code == 503 and "password" not in res.text


def test_expired_and_tampered_tokens_are_rejected(app_client, world):
    secret = get_settings().jwt_secret.get_secret_value()
    base = {"sub": str(world.owner_a.id), "tenant_id": str(world.tenant_a.id), "roles": ["owner"], "type": "access"}
    expired = jwt.encode({**base, "exp": datetime.now(UTC) - timedelta(minutes=1)}, secret, algorithm="HS256")
    forged = jwt.encode({**base, "exp": datetime.now(UTC) + timedelta(minutes=5)}, "wrong-secret-" + "x" * 40, "HS256")
    refresh_as_access = jwt.encode(
        {**base, "type": "refresh", "exp": datetime.now(UTC) + timedelta(minutes=5)}, secret, algorithm="HS256"
    )
    for token in (expired, forged, refresh_as_access):
        res = app_client.get("/api/v1/properties", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 401 and res.json()["message"] == "Authentication failed."


def test_roles_in_a_token_are_ignored_server_side(app_client, world):
    """A resident who edits their token to claim 'owner' still has only their database roles."""
    secret = get_settings().jwt_secret.get_secret_value()
    claims = {
        "sub": str(world.resident_a.id),
        "tenant_id": str(world.tenant_a.id),
        "roles": ["owner", "super_admin"],
        "type": "access",
        "exp": datetime.now(UTC) + timedelta(minutes=5),
    }
    token = jwt.encode(claims, secret, algorithm="HS256")
    res = app_client.get("/api/v1/properties", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 403


def test_resident_authorization(app_client, world):
    hr = auth(app_client, "resident.a@example.com")
    assert app_client.get("/api/v1/auth/me", headers=hr).json()["data"]["roles"] == ["resident"]
    assert [t["id"] for t in _ok(app_client.get("/api/v1/tenants", headers=hr))] == [str(world.tenant_a.id)]
    for method, path, body in (
        (
            "post",
            "/api/v1/users",
            {
                "tenant_id": str(world.tenant_a.id),
                "full_name": "X",
                "email": "x@x.com",
                "mobile_number": "1",
                "password": PASSWORD,
            },
        ),
        (
            "post",
            "/api/v1/tenants",
            {"id": str(world.tenant_a.id), "business_name": "X", "owner_name": "X", "email": "x@x.com"},
        ),
        ("post", "/api/v1/roles", {"name": "x"}),
        ("delete", f"/api/v1/users/{world.owner_a.id}", None),
    ):
        res = (
            getattr(app_client, method)(path, json=body, headers=hr)
            if body
            else getattr(app_client, method)(path, headers=hr)
        )
        assert res.status_code == 403, (method, path, res.text)
