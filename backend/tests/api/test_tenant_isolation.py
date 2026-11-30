"""Business (tenant) isolation: Owner B must never see or change Owner A's data, and residents
must not reach management endpoints. Other businesses' records answer 404, so ids can't be probed."""

import pytest

from tests.conftest import auth, property_body


@pytest.fixture()
def a_structure(app_client, world):
    h = auth(app_client, "owner.a@example.com")
    post = lambda path, body: app_client.post(path, json=body, headers=h).json()["data"]  # noqa: E731
    p = post("/api/v1/properties", property_body(world.tenant_a.id))
    b = post(
        "/api/v1/buildings", {"property_id": p["id"], "building_name": "A", "building_code": "A", "total_floors": 1}
    )
    f = post("/api/v1/floors", {"building_id": b["id"], "floor_number": 0, "floor_name": "Ground", "total_rooms": 1})
    r = post(
        "/api/v1/rooms",
        {"floor_id": f["id"], "room_number": "1", "room_type": "Single", "capacity": 1, "monthly_rent": 5000},
    )
    bed = post("/api/v1/beds", {"room_id": r["id"], "bed_number": "1A", "bed_type": "Single", "monthly_rent": 5000})
    return {"properties": p, "buildings": b, "floors": f, "rooms": r, "beds": bed}


RESOURCES = ["properties", "buildings", "floors", "rooms", "beds"]


@pytest.mark.parametrize("resource", RESOURCES)
def test_other_business_cannot_list_read_update_or_delete(app_client, world, a_structure, resource):
    hb = auth(app_client, "owner.b@example.com")
    rec = a_structure[resource]
    assert app_client.get(f"/api/v1/{resource}", headers=hb).json()["data"] == []
    assert app_client.get(f"/api/v1/{resource}?id={rec['id']}", headers=hb).status_code == 404
    assert app_client.delete(f"/api/v1/{resource}/{rec['id']}", headers=hb).status_code == 404
    update = {k: v for k, v in rec.items() if k not in ("created_at", "updated_at")}
    assert app_client.post(f"/api/v1/{resource}", json=update, headers=hb).status_code == 404
    # Owner A still sees it, unchanged.
    ha = auth(app_client, "owner.a@example.com")
    assert (
        app_client.get(f"/api/v1/{resource}?id={rec['id']}", headers=ha).json()["data"]["updated_at"]
        == rec["updated_at"]
    )


def test_cannot_create_records_in_another_business(app_client, world, a_structure):
    hb = auth(app_client, "owner.b@example.com")
    res = app_client.post("/api/v1/properties", json=property_body(world.tenant_a.id, code="HACK"), headers=hb)
    assert res.status_code == 403
    res = app_client.post(
        "/api/v1/buildings",
        json={
            "property_id": a_structure["properties"]["id"],
            "building_name": "X",
            "building_code": "X",
            "total_floors": 1,
        },
        headers=hb,
    )
    assert res.status_code == 404
    res = app_client.post(
        "/api/v1/users",
        json={
            "tenant_id": str(world.tenant_a.id),
            "full_name": "Spy",
            "email": "spy@example.com",
            "mobile_number": "9",
        },
        headers=hb,
    )
    assert res.status_code == 403


def test_users_and_role_assignments_are_isolated(app_client, world):
    hb = auth(app_client, "owner.b@example.com")
    emails = {u["email"] for u in app_client.get("/api/v1/users", headers=hb).json()["data"]}
    assert emails == {"owner.b@example.com"}
    tenants = {ur["tenant_id"] for ur in app_client.get("/api/v1/user-roles", headers=hb).json()["data"]}
    assert tenants == {str(world.tenant_b.id)}
    assert app_client.get(f"/api/v1/users?id={world.owner_a.id}", headers=hb).status_code == 404


def test_business_records_visible_only_to_their_owner(app_client, world):
    hb = auth(app_client, "owner.b@example.com")
    ids = [t["id"] for t in app_client.get("/api/v1/tenants", headers=hb).json()["data"]]
    assert ids == [str(world.tenant_b.id)]
    assert app_client.get(f"/api/v1/tenants?id={world.tenant_a.id}", headers=hb).status_code == 404
    assert (
        app_client.post(
            "/api/v1/tenants", json={"business_name": "New", "owner_name": "X", "email": "x@example.com"}, headers=hb
        ).status_code
        == 403
    )
    assert app_client.delete(f"/api/v1/tenants/{world.tenant_b.id}", headers=hb).status_code == 403
    root = auth(app_client, "root@example.com")
    assert len(app_client.get("/api/v1/tenants", headers=root).json()["data"]) == 3


def test_residents_cannot_use_management_endpoints(app_client, world, a_structure):
    hr = auth(app_client, "resident.a@example.com")
    for resource in RESOURCES + ["users", "user-roles"]:
        res = app_client.get(f"/api/v1/{resource}", headers=hr)
        assert res.status_code == 403, resource
        assert res.json()["message"] == "Access denied."
    assert (
        app_client.post("/api/v1/properties", json=property_body(world.tenant_a.id, code="R"), headers=hr).status_code
        == 403
    )
