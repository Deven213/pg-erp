"""Phase A — structure management: parent filters (contract v0.2), room sharing capacity (D2),
occupied beds, Owner/Manager access and business isolation."""

from tests.conftest import PASSWORD, auth, property_body


def _ok(res):
    assert res.status_code == 200, res.text
    return res.json()["data"]


def _staff(client, world, h_owner, email, role, mobile):
    uid = _ok(
        client.post(
            "/api/v1/users",
            json={
                "tenant_id": str(world.tenant_a.id),
                "full_name": role,
                "email": email,
                "mobile_number": mobile,
                "password": PASSWORD,
            },
            headers=h_owner,
        )
    )["id"]
    _ok(
        client.post(
            "/api/v1/user-roles",
            json={"user_id": uid, "role_id": str(world.roles[role].id), "tenant_id": str(world.tenant_a.id)},
            headers=h_owner,
        )
    )
    return auth(client, email)


def _tree(client, h, tenant_id, code, capacity=2, rent="6000"):
    """property → building → floor → room; returns the ids."""
    pid = _ok(client.post("/api/v1/properties", json=property_body(tenant_id, code=code), headers=h))["id"]
    bid = _ok(
        client.post(
            "/api/v1/buildings",
            json={"property_id": pid, "building_name": f"Block {code}", "building_code": code, "total_floors": 2},
            headers=h,
        )
    )["id"]
    fid = _ok(
        client.post(
            "/api/v1/floors",
            json={"building_id": bid, "floor_number": 1, "floor_name": "First", "total_rooms": 2},
            headers=h,
        )
    )["id"]
    rid = _ok(
        client.post(
            "/api/v1/rooms",
            json={
                "floor_id": fid,
                "room_number": "101",
                "room_type": f"{capacity}-sharing",
                "capacity": capacity,
                "monthly_rent": rent,
            },
            headers=h,
        )
    )["id"]
    return {"property": pid, "building": bid, "floor": fid, "room": rid}


def _bed(client, h, room_id, number, rent="6000", status=None):
    body = {"room_id": room_id, "bed_number": number, "bed_type": "Single", "monthly_rent": rent}
    if status:
        body["status"] = status
    return client.post("/api/v1/beds", json=body, headers=h)


def _room_update(client, h, room_id, **changes):
    """POST with id updates; the v0.1.0 body still requires every required field, so send the current record."""
    cur = _ok(client.get(f"/api/v1/rooms?id={room_id}", headers=h))
    body = {k: cur[k] for k in ("floor_id", "room_number", "room_type", "capacity", "monthly_rent", "status")}
    return client.post("/api/v1/rooms", json={"id": room_id, **body, **changes}, headers=h)


def _bed_update(client, h, bed_id, **changes):
    cur = _ok(client.get(f"/api/v1/beds?id={bed_id}", headers=h))
    body = {k: cur[k] for k in ("room_id", "bed_number", "bed_type", "monthly_rent", "status")}
    return client.post("/api/v1/beds", json={"id": bed_id, **body, **changes}, headers=h)


# ---------- parent filters ----------


def test_parent_filters_return_only_children_of_that_parent(app_client, world):
    h = auth(app_client, "owner.a@example.com")
    one = _tree(app_client, h, world.tenant_a.id, "P1")
    two = _tree(app_client, h, world.tenant_a.id, "P2")
    for tree in (one, two):
        _ok(_bed(app_client, h, tree["room"], "A"))

    def ids(path):
        return {r["id"] for r in _ok(app_client.get(path, headers=h))}

    assert ids(f"/api/v1/buildings?property_id={one['property']}") == {one["building"]}
    assert ids(f"/api/v1/floors?building_id={one['building']}") == {one["floor"]}
    assert ids(f"/api/v1/floors?property_id={two['property']}") == {two["floor"]}
    assert ids(f"/api/v1/rooms?floor_id={one['floor']}") == {one["room"]}
    assert ids(f"/api/v1/rooms?building_id={two['building']}") == {two["room"]}
    assert ids(f"/api/v1/rooms?property_id={one['property']}") == {one["room"]}
    beds_one = _ok(app_client.get(f"/api/v1/beds?room_id={one['room']}", headers=h))
    assert [b["room_id"] for b in beds_one] == [one["room"]]
    assert len(_ok(app_client.get(f"/api/v1/beds?floor_id={two['floor']}", headers=h))) == 1
    assert len(_ok(app_client.get(f"/api/v1/beds?building_id={two['building']}", headers=h))) == 1
    assert len(_ok(app_client.get(f"/api/v1/beds?property_id={one['property']}", headers=h))) == 1
    # Without a filter the v0.1.0 behaviour is unchanged: everything in the business.
    assert len(_ok(app_client.get("/api/v1/beds", headers=h))) == 2
    # Filters combine with each other.
    assert _ok(app_client.get(f"/api/v1/beds?room_id={one['room']}&property_id={two['property']}", headers=h)) == []


def test_parent_filters_never_reveal_another_business(app_client, world):
    a = auth(app_client, "owner.a@example.com")
    b = auth(app_client, "owner.b@example.com")
    tree_b = _tree(app_client, b, world.tenant_b.id, "B1")
    _ok(_bed(app_client, b, tree_b["room"], "B"))
    for path in (
        f"/api/v1/buildings?property_id={tree_b['property']}",
        f"/api/v1/floors?building_id={tree_b['building']}",
        f"/api/v1/rooms?floor_id={tree_b['floor']}",
        f"/api/v1/beds?room_id={tree_b['room']}",
        f"/api/v1/beds?property_id={tree_b['property']}",
    ):
        assert _ok(app_client.get(path, headers=a)) == [], path


def test_invalid_filter_value_is_a_validation_error(app_client, world):
    h = auth(app_client, "owner.a@example.com")
    res = app_client.get("/api/v1/rooms?floor_id=not-a-uuid", headers=h)
    assert res.status_code == 422


# ---------- room sharing capacity (D2) ----------


def test_room_never_holds_more_beds_than_its_capacity(app_client, world):
    h = auth(app_client, "owner.a@example.com")
    t = _tree(app_client, h, world.tenant_a.id, "CAP", capacity=2)
    _ok(_bed(app_client, h, t["room"], "A"))
    _ok(_bed(app_client, h, t["room"], "B"))
    full = _bed(app_client, h, t["room"], "C")
    assert full.status_code == 409
    assert full.json()["message"] == "Room is full."
    assert "2 of 2 beds" in full.json()["errorMessage"]
    # Deleting a bed frees a slot.
    beds = _ok(app_client.get(f"/api/v1/beds?room_id={t['room']}", headers=h))
    assert app_client.delete(f"/api/v1/beds/{beds[0]['id']}", headers=h).status_code == 200
    _ok(_bed(app_client, h, t["room"], "C"))


def test_bed_cannot_move_into_a_full_room(app_client, world):
    h = auth(app_client, "owner.a@example.com")
    t = _tree(app_client, h, world.tenant_a.id, "MV", capacity=1)
    other = _ok(
        app_client.post(
            "/api/v1/rooms",
            json={
                "floor_id": t["floor"],
                "room_number": "102",
                "room_type": "1-sharing",
                "capacity": 1,
                "monthly_rent": 5000,
            },
            headers=h,
        )
    )["id"]
    _ok(_bed(app_client, h, t["room"], "A"))
    moving = _ok(_bed(app_client, h, other, "B"))
    res = _bed_update(app_client, h, moving["id"], room_id=t["room"])
    assert res.status_code == 409 and res.json()["message"] == "Room is full."
    # Editing a bed in place (rent, status) is not a capacity change.
    _ok(_bed_update(app_client, h, moving["id"], monthly_rent=5500))


def test_capacity_cannot_drop_below_bed_count_or_change_while_occupied(app_client, world):
    h = auth(app_client, "owner.a@example.com")
    t = _tree(app_client, h, world.tenant_a.id, "CC", capacity=3)
    _ok(_bed(app_client, h, t["room"], "A"))
    second = _ok(_bed(app_client, h, t["room"], "B"))
    low = _room_update(app_client, h, t["room"], capacity=1)
    assert low.status_code == 409 and low.json()["message"] == "Capacity is too low."
    # Equal to the bed count is fine, and so is raising it.
    assert _ok(_room_update(app_client, h, t["room"], capacity=2))["capacity"] == 2
    assert _ok(_room_update(app_client, h, t["room"], capacity=4))["capacity"] == 4
    # An occupied bed (active resident) freezes capacity, but other room edits still work.
    _ok(_bed_update(app_client, h, second["id"], status="occupied"))
    frozen = _room_update(app_client, h, t["room"], capacity=5)
    assert frozen.status_code == 409 and frozen.json()["message"] == "Room is in use."
    _ok(_room_update(app_client, h, t["room"], monthly_rent=6500))


def test_occupied_bed_cannot_be_deleted_or_moved(app_client, world):
    h = auth(app_client, "owner.a@example.com")
    t = _tree(app_client, h, world.tenant_a.id, "OC", capacity=2)
    other = _ok(
        app_client.post(
            "/api/v1/rooms",
            json={
                "floor_id": t["floor"],
                "room_number": "102",
                "room_type": "2-sharing",
                "capacity": 2,
                "monthly_rent": 5000,
            },
            headers=h,
        )
    )["id"]
    bed = _ok(_bed(app_client, h, t["room"], "A", status="occupied"))
    deleted = app_client.delete(f"/api/v1/beds/{bed['id']}", headers=h)
    assert deleted.status_code == 409 and deleted.json()["message"] == "Bed is occupied."
    moved = _bed_update(app_client, h, bed["id"], room_id=other)
    assert moved.status_code == 409 and moved.json()["message"] == "Bed is occupied."
    _ok(_bed_update(app_client, h, bed["id"], status="available"))
    assert app_client.delete(f"/api/v1/beds/{bed['id']}", headers=h).status_code == 200


def test_bed_rent_is_per_bed_and_independent_of_room_rent(app_client, world):
    h = auth(app_client, "owner.a@example.com")
    t = _tree(app_client, h, world.tenant_a.id, "RENT", capacity=2, rent="6000")
    a = _ok(_bed(app_client, h, t["room"], "A", rent="6000"))
    b = _ok(_bed(app_client, h, t["room"], "B", rent="6500.50"))
    _ok(_room_update(app_client, h, t["room"], monthly_rent=7000))
    beds = {x["id"]: x for x in _ok(app_client.get(f"/api/v1/beds?room_id={t['room']}", headers=h))}
    # Changing the room's default rent never rewrites existing beds' rent.
    assert float(beds[a["id"]]["monthly_rent"]) == 6000
    assert float(beds[b["id"]]["monthly_rent"]) == 6500.50


# ---------- roles ----------


def test_manager_manages_structure_and_accountant_caretaker_cannot(app_client, world):
    owner = auth(app_client, "owner.a@example.com")
    t = _tree(app_client, owner, world.tenant_a.id, "ROLE", capacity=2)
    mgr = _staff(app_client, world, owner, "mgr@example.com", "manager", "9844444441")
    acc = _staff(app_client, world, owner, "acc@example.com", "accountant", "9844444442")
    care = _staff(app_client, world, owner, "care@example.com", "caretaker", "9844444443")

    bed = _ok(_bed(app_client, mgr, t["room"], "M1"))
    _ok(_room_update(app_client, mgr, t["room"], capacity=3))
    assert len(_ok(app_client.get(f"/api/v1/beds?room_id={t['room']}", headers=mgr))) == 1
    for h in (acc, care):
        assert app_client.get(f"/api/v1/beds?room_id={t['room']}", headers=h).status_code == 403
        assert _bed(app_client, h, t["room"], "X").status_code == 403
        assert app_client.delete(f"/api/v1/beds/{bed['id']}", headers=h).status_code == 403
    assert app_client.delete(f"/api/v1/beds/{bed['id']}", headers=mgr).status_code == 200


def test_other_business_cannot_add_beds_to_my_room(app_client, world):
    a = auth(app_client, "owner.a@example.com")
    b = auth(app_client, "owner.b@example.com")
    t = _tree(app_client, a, world.tenant_a.id, "ISO", capacity=2)
    res = _bed(app_client, b, t["room"], "X")
    assert res.status_code == 404
    own = _ok(app_client.get(f"/api/v1/rooms?id={t['room']}", headers=a))
    body = {k: own[k] for k in ("floor_id", "room_number", "room_type", "monthly_rent")}
    res = app_client.post("/api/v1/rooms", json={"id": t["room"], **body, "capacity": 1}, headers=b)
    assert res.status_code == 404
    assert app_client.get(f"/api/v1/rooms?id={t['room']}", headers=b).status_code == 404
