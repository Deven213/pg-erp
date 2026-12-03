"""Phase A (structure management) end-to-end check against a running backend, using ONLY the labelled
development test accounts (reports/local/dev-test-accounts.txt). Every record it creates belongs to the
"ZZ DEV TEST – Business A" business, is named "ZZ DEV TEST …", and is deleted again at the end (soft delete,
like every delete in the API; the rows are removed for good only by dev_test_accounts.py cleanup).
Prints results only — never passwords or tokens.

    python scripts/e2e_phase_a.py http://127.0.0.1:8000          (local server, `run.ps1 serve`)
    python scripts/e2e_phase_a.py https://pg-erp-api-v2.onrender.com
"""

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e2e_live import load_accounts  # noqa: E402

results: list[bool] = []


def check(label: str, ok: bool, detail: str = "") -> bool:
    results.append(ok)
    print(f"   {'PASS' if ok else 'FAIL'}  {label}{('  [' + detail + ']') if detail and not ok else ''}")
    return ok


class Api:
    def __init__(self, base: str):
        local = base.startswith(("http://127.0.0.1", "http://localhost"))
        if not (base.startswith("https://") or local):
            raise ValueError("HTTPS URL required (plain http only for a local server)")
        self.base = base.rstrip("/")

    def call(self, method, path, body=None, token=None, **query):
        url = self.base + path + (("?" + urlencode(query)) if query else "")
        headers = {"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})}
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers=headers)  # noqa: S310 - scheme checked
        try:
            with urllib.request.urlopen(req, timeout=90) as r:  # noqa: S310
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"null")


def main(base: str) -> int:
    api = Api(base)
    acc = load_accounts()
    tok, tenant = {}, {}
    for key in ("owner_a", "manager_a", "accountant_a", "owner_b"):
        s, b = api.call("POST", "/api/v1/auth/login", {"email": acc[key]["email"], "password": acc[key]["password"]})
        check(f"login {key}", s == 200, str(s))
        tok[key] = b["data"]["access_token"] if s == 200 else None
        tenant[key] = b["data"]["user"]["tenant_id"] if s == 200 else None
    tenant_a = tenant["owner_a"]
    owner, mgr, acct, other = tok["owner_a"], tok["manager_a"], tok["accountant_a"], tok["owner_b"]
    stamp = time.strftime("%H%M%S")
    created: list[tuple[str, str]] = []  # (resource, id) in creation order

    def post(resource, body, token=owner):
        s, b = api.call("POST", f"/api/v1/{resource}", body, token)
        if s == 200 and "id" not in body:
            created.append((resource, b["data"]["id"]))
        return s, b

    def ids(resource, token=owner, **query):
        s, b = api.call("GET", f"/api/v1/{resource}", token=token, **query)
        return s, {r["id"] for r in (b.get("data") or [])} if s == 200 else set()

    try:
        print("Structure: property → building → floor → room (2-sharing) → beds")
        s, b = post(
            "properties",
            {
                "tenant_id": tenant_a,
                "property_name": f"ZZ DEV TEST – Phase A {stamp}",
                "property_code": f"ZZA-{stamp}",
                "address": "Test address (development data)",
                "city": "Vadodara",
                "state": "Gujarat",
                "pincode": "390001",
                "property_type": "Boys PG",
            },
        )
        check("create property", s == 200, str(s))
        pid = b["data"]["id"]
        s, b = post(
            "buildings",
            {"property_id": pid, "building_name": "ZZ DEV TEST Block", "building_code": "ZZ", "total_floors": 1},
        )
        check("create building", s == 200, str(s))
        bid = b["data"]["id"]
        s, b = post("floors", {"building_id": bid, "floor_number": 0, "floor_name": "Ground floor", "total_rooms": 1})
        check("create floor", s == 200, str(s))
        fid = b["data"]["id"]
        room_body = {"floor_id": fid, "room_number": "Z1", "room_type": "Non-AC", "capacity": 2, "monthly_rent": "6000"}
        s, b = post("rooms", room_body)
        check("create room with sharing capacity 2", s == 200 and b["data"]["capacity"] == 2, str(s))
        rid = b["data"]["id"]

        def bed(number, rent="6000", token=owner, status="available"):
            body = {"room_id": rid, "bed_number": number, "bed_type": "Single", "monthly_rent": rent, "status": status}
            return post("beds", body, token)

        s, a = bed("Z1-A")
        check("bed A at room rent", s == 200 and float(a["data"]["monthly_rent"]) == 6000, str(s))
        s, bb = bed("Z1-B", rent="6500.50")
        check("bed B with its own rent", s == 200 and float(bb["data"]["monthly_rent"]) == 6500.5, str(s))
        s, b = bed("Z1-C")
        check("3rd bed in a 2-sharing room → 409 Room is full.", s == 409 and b["message"] == "Room is full.", str(s))

        print("Parent filters (contract v0.2)")
        check("buildings?property_id", ids("buildings", property_id=pid)[1] == {bid})
        check("floors?building_id", ids("floors", building_id=bid)[1] == {fid})
        check("rooms?floor_id", ids("rooms", floor_id=fid)[1] == {rid})
        check("beds?room_id", ids("beds", room_id=rid)[1] == {a["data"]["id"], bb["data"]["id"]})
        check("beds?property_id", len(ids("beds", property_id=pid)[1]) == 2)

        print("Capacity rules (D2) and occupied beds")
        s, b = api.call("POST", "/api/v1/rooms", {**room_body, "id": rid, "capacity": 1}, owner)
        check("capacity below bed count → 409", s == 409 and b["message"] == "Capacity is too low.", str(s))
        s, b = api.call("POST", "/api/v1/rooms", {**room_body, "id": rid, "capacity": 3}, mgr)
        check("manager raises capacity to 3", s == 200 and b["data"]["capacity"] == 3, str(s))
        s, c = bed("Z1-C", rent="5500", token=mgr)
        check("manager adds bed C", s == 200, str(s))
        bed_b = {"room_id": rid, "bed_number": "Z1-B", "bed_type": "Single", "monthly_rent": "6500.50"}
        s, _ = api.call("POST", "/api/v1/beds", {**bed_b, "id": bb["data"]["id"], "status": "occupied"}, owner)
        check("mark bed B occupied", s == 200, str(s))
        s, b = api.call("POST", "/api/v1/rooms", {**room_body, "id": rid, "capacity": 4}, owner)
        check("capacity change with an occupied bed → 409", s == 409 and b["message"] == "Room is in use.", str(s))
        s, b = api.call("DELETE", f"/api/v1/beds/{bb['data']['id']}", token=owner)
        check("delete occupied bed → 409", s == 409 and b["message"] == "Bed is occupied.", str(s))
        s, b = api.call("POST", "/api/v1/rooms", {**room_body, "id": rid, "monthly_rent": "7000", "capacity": 3}, owner)
        s2, beds = api.call("GET", "/api/v1/beds", token=owner, room_id=rid)
        rents = sorted(float(x["monthly_rent"]) for x in beds["data"])
        check("room rent change leaves bed rents unchanged", s == 200 and rents == [5500, 6000, 6500.5], str(rents))

        print("Roles and business isolation")
        s, _ = api.call("GET", "/api/v1/beds", token=acct, room_id=rid)
        check("accountant cannot list beds → 403", s == 403, str(s))
        s, _ = api.call(
            "POST",
            "/api/v1/beds",
            {"room_id": rid, "bed_number": "X", "bed_type": "S", "monthly_rent": 1},
            acct,
        )
        check("accountant cannot add a bed → 403", s == 403, str(s))
        check("other business: filtered list is empty", ids("beds", token=other, room_id=rid)[1] == set())
        s, _ = api.call("GET", "/api/v1/rooms", token=other, id=rid)
        check("other business: room → 404", s == 404, str(s))
        s, _ = api.call(
            "POST",
            "/api/v1/beds",
            {"room_id": rid, "bed_number": "X", "bed_type": "S", "monthly_rent": 1},
            other,
        )
        check("other business: add bed to my room → 404", s == 404, str(s))
    finally:
        print("Cleanup (soft delete of everything this run created)")
        if owner:
            for bed_id in [i for r, i in created if r == "beds"]:
                s, cur = api.call("GET", "/api/v1/beds", token=owner, id=bed_id)
                if s == 200 and cur["data"]["status"] == "occupied":
                    body = {k: cur["data"][k] for k in ("room_id", "bed_number", "bed_type", "monthly_rent")}
                    api.call("POST", "/api/v1/beds", {**body, "id": bed_id, "status": "available"}, owner)
            for resource, rec_id in reversed(created):
                s, _ = api.call("DELETE", f"/api/v1/{resource}/{rec_id}", token=owner)
                check(f"delete {resource[:-1] if resource != 'properties' else 'property'}", s == 200, str(s))
    passed = sum(results)
    print(f"RESULT: {passed}/{len(results)} passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"))
