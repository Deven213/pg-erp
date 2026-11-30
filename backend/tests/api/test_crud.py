"""Create / read / update / delete through the property → building → floor → room → bed chain,
plus users, roles and role assignments."""

from tests.conftest import PASSWORD, auth, login, new_id, property_body


def _ok(res, status=200):
    assert res.status_code == status, res.text
    return res.json()["data"]


def test_property_crud_and_partial_update(app_client, world):
    h = auth(app_client, "owner.a@example.com")
    created = _ok(
        app_client.post(
            "/api/v1/properties",
            json=property_body(world.tenant_a.id, image_url="https://cdn.example.com/p.jpg"),
            headers=h,
        )
    )
    assert created["status"] == "active" and created["tenant_id"] == str(world.tenant_a.id)
    pid = created["id"]

    listed = _ok(app_client.get("/api/v1/properties", headers=h))
    assert [p["id"] for p in listed] == [pid]
    one = _ok(app_client.get(f"/api/v1/properties?id={pid}", headers=h))
    assert one["property_code"] == "P-1"

    # Fields not sent are left unchanged (image_url survives an update that omits it).
    updated = _ok(
        app_client.post(
            "/api/v1/properties",
            json={**property_body(world.tenant_a.id), "id": pid, "property_name": "Renamed"},
            headers=h,
        )
    )
    assert updated["property_name"] == "Renamed" and updated["image_url"] == "https://cdn.example.com/p.jpg"

    assert _ok(app_client.delete(f"/api/v1/properties/{pid}", headers=h)) is None
    assert app_client.get(f"/api/v1/properties?id={pid}", headers=h).status_code == 404


def test_property_code_unique_within_a_business_only(app_client, world):
    ha, hb = auth(app_client, "owner.a@example.com"), auth(app_client, "owner.b@example.com")
    _ok(app_client.post("/api/v1/properties", json=property_body(world.tenant_a.id), headers=ha))
    dup = app_client.post("/api/v1/properties", json=property_body(world.tenant_a.id), headers=ha)
    assert dup.status_code == 409 and dup.json()["success"] is False
    _ok(app_client.post("/api/v1/properties", json=property_body(world.tenant_b.id), headers=hb))


def test_structure_chain_and_restricted_delete(app_client, world):
    h = auth(app_client, "owner.a@example.com")
    pid = _ok(app_client.post("/api/v1/properties", json=property_body(world.tenant_a.id), headers=h))["id"]
    bid = _ok(
        app_client.post(
            "/api/v1/buildings",
            json={"property_id": pid, "building_name": "Block A", "building_code": "A", "total_floors": 3},
            headers=h,
        )
    )["id"]
    fid = _ok(
        app_client.post(
            "/api/v1/floors",
            json={"building_id": bid, "floor_number": 1, "floor_name": "First", "total_rooms": 4},
            headers=h,
        )
    )["id"]
    rid = _ok(
        app_client.post(
            "/api/v1/rooms",
            json={
                "floor_id": fid,
                "room_number": "101",
                "room_type": "Triple",
                "capacity": 3,
                "monthly_rent": "7500.50",
            },
            headers=h,
        )
    )["id"]
    bed = _ok(
        app_client.post(
            "/api/v1/beds",
            json={"room_id": rid, "bed_number": "101-A", "bed_type": "Single", "monthly_rent": 7500},
            headers=h,
        )
    )
    assert bed["status"] == "available"
    _ok(app_client.post("/api/v1/room-amenities", json={"room_id": rid, "amenity_name": "Wi-Fi"}, headers=h))

    assert len(_ok(app_client.get("/api/v1/beds", headers=h))) == 1
    bad = app_client.post(
        "/api/v1/beds",
        json={"room_id": rid, "bed_number": "X", "bed_type": "S", "monthly_rent": 1, "status": "broken"},
        headers=h,
    )
    assert bad.status_code == 422
    # A property that still has buildings can't be deleted (no silent cascade).
    blocked = app_client.delete(f"/api/v1/properties/{pid}", headers=h)
    assert blocked.status_code == 409
    assert app_client.get(f"/api/v1/buildings?id={bid}", headers=h).status_code == 200


def test_parent_must_exist(app_client, world):
    h = auth(app_client, "owner.a@example.com")
    res = app_client.post(
        "/api/v1/buildings",
        json={"property_id": new_id(), "building_name": "X", "building_code": "X", "total_floors": 1},
        headers=h,
    )
    assert res.status_code == 404 and res.json()["errorMessage"] == "The property was not found."


def test_users_hash_passwords_and_protect_self(app_client, world):
    h = auth(app_client, "owner.a@example.com")
    body = {
        "tenant_id": str(world.tenant_a.id),
        "full_name": "Staff One",
        "email": "Staff.One@Example.com",
        "mobile_number": "9811111111",
        "password": PASSWORD,
    }
    user = _ok(app_client.post("/api/v1/users", json=body, headers=h))
    assert user["email"] == "staff.one@example.com"
    assert "password" not in user and "password_hash" not in user
    assert login(app_client, "staff.one@example.com").status_code == 200  # hashed password works
    assert app_client.post("/api/v1/users", json=body, headers=h).status_code == 409
    assert app_client.delete(f"/api/v1/users/{world.owner_a.id}", headers=h).status_code == 403


def test_roles_are_platform_managed(app_client, world):
    owner = auth(app_client, "owner.a@example.com")
    assert len(_ok(app_client.get("/api/v1/roles", headers=owner))) == 4
    assert app_client.post("/api/v1/roles", json={"name": "manager"}, headers=owner).status_code == 403
    root = auth(app_client, "root@example.com")
    role = _ok(app_client.post("/api/v1/roles", json={"name": "manager"}, headers=root))
    perm = _ok(
        app_client.post(
            "/api/v1/permissions", json={"permission_key": "properties.manage", "module": "properties"}, headers=root
        )
    )
    _ok(
        app_client.post(
            "/api/v1/role-permissions", json={"role_id": role["id"], "permission_id": perm["id"]}, headers=root
        )
    )


def test_user_role_assignment_rules(app_client, world):
    h = auth(app_client, "owner.a@example.com")
    assigned = app_client.post(
        "/api/v1/user-roles",
        json={
            "user_id": str(world.resident_a.id),
            "role_id": str(world.roles["admin"].id),
            "tenant_id": str(world.tenant_a.id),
        },
        headers=h,
    )
    assert assigned.status_code == 200
    escalate = app_client.post(
        "/api/v1/user-roles",
        json={
            "user_id": str(world.resident_a.id),
            "role_id": str(world.roles["super_admin"].id),
            "tenant_id": str(world.tenant_a.id),
        },
        headers=h,
    )
    assert escalate.status_code == 403
