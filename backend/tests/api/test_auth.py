"""Authentication: contract shape, exact error messages, token rotation and revocation."""

from tests.conftest import auth, login

ENVELOPE = {"success", "message", "errorMessage", "data"}


def test_health_matches_existing_contract(app_client):
    res = app_client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"success": True, "message": "Service is healthy.", "errorMessage": None, "data": None}


def test_database_health(app_client):
    res = app_client.get("/health/database")
    assert res.status_code == 200 and res.json()["data"] == {"database": "ok"}


def test_login_returns_tokens_role_and_business(app_client, world):
    res = login(app_client, "Owner.A@example.com ")
    assert res.status_code == 200
    body = res.json()
    assert set(body) == ENVELOPE and body["success"] is True
    data = body["data"]
    assert data["token_type"] == "bearer" and data["expires_in"] > 0
    assert len(data["refresh_token"]) >= 20 and data["access_token"].count(".") == 2
    assert data["user"]["roles"] == ["owner"]
    assert data["user"]["tenant_id"] == str(world.tenant_a.id)
    assert "password" not in str(data) and "password_hash" not in str(data)


def test_login_failures_use_the_live_api_message(app_client, world):
    expected = {
        "success": False,
        "message": "Login failed.",
        "errorMessage": "Email or password is incorrect, or the account is inactive.",
        "data": None,
    }
    assert login(app_client, "owner.a@example.com", "wrong-password").json() == expected
    assert login(app_client, "nobody@example.com").json() == expected
    world.owner_b.is_active = False
    world.db.commit()
    assert login(app_client, "owner.b@example.com").status_code == 401


def test_suspended_business_cannot_sign_in(app_client, world):
    world.tenant_a.status = "suspended"
    world.db.commit()
    assert login(app_client, "owner.a@example.com").status_code == 401


def test_missing_and_invalid_tokens_match_live_api(app_client, world):
    res = app_client.get("/api/v1/properties")
    assert res.status_code == 401
    assert res.json() == {
        "success": False,
        "message": "Authentication required.",
        "errorMessage": "A valid Bearer access token is required.",
        "data": [],
    }
    res = app_client.get("/api/v1/properties", headers={"Authorization": "Bearer not.a.jwt"})
    assert res.json() == {
        "success": False,
        "message": "Authentication failed.",
        "errorMessage": "The access token is invalid or expired.",
        "data": [],
    }


def test_deactivated_user_loses_access_immediately(app_client, world):
    headers = auth(app_client, "owner.a@example.com")
    world.owner_a.is_active = False
    world.db.commit()
    assert app_client.get("/api/v1/properties", headers=headers).status_code == 401


def test_validation_error_matches_live_api(app_client):
    res = app_client.post("/api/v1/auth/login", json={"email": ""})
    assert res.status_code == 422
    assert res.json() == {
        "success": False,
        "message": "Request validation failed.",
        "errorMessage": "Please check the request data and try again.",
        "data": None,
    }


def test_refresh_rotates_and_detects_reuse(app_client, world):
    first = login(app_client, "owner.a@example.com").json()["data"]
    res = app_client.post("/api/v1/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert res.status_code == 200
    second = res.json()["data"]
    assert second["refresh_token"] != first["refresh_token"]
    # Reusing the old (rotated) token is rejected and revokes the whole session family.
    reuse = app_client.post("/api/v1/auth/refresh", json={"refresh_token": first["refresh_token"]})
    assert reuse.json()["message"] == "Token refresh failed."
    assert app_client.post("/api/v1/auth/refresh", json={"refresh_token": second["refresh_token"]}).status_code == 401


def test_logout_revokes_and_second_logout_matches_live_api(app_client, world):
    token = login(app_client, "owner.a@example.com").json()["data"]["refresh_token"]
    assert app_client.post("/api/v1/auth/logout", json={"refresh_token": token}).status_code == 200
    again = app_client.post("/api/v1/auth/logout", json={"refresh_token": token})
    assert again.json() == {
        "success": False,
        "message": "Logout failed.",
        "errorMessage": "Refresh token is invalid or already revoked.",
        "data": None,
    }
    assert app_client.post("/api/v1/auth/refresh", json={"refresh_token": token}).status_code == 401


def test_me_returns_server_side_role_and_business(app_client, world):
    res = app_client.get("/api/v1/auth/me", headers=auth(app_client, "resident.a@example.com"))
    assert res.json()["data"]["roles"] == ["resident"]
    assert res.json()["data"]["tenant_id"] == str(world.tenant_a.id)
