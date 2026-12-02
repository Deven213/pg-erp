"""End-to-end test against a DEPLOYED backend using the development test accounts
(reports/local/dev-test-accounts.txt, created by dev_test_accounts.py). All records it creates belong to the
"ZZ DEV TEST" businesses and are deleted again by the test. Prints results only — never passwords or tokens.

    python scripts/e2e_live.py https://pg-erp-api-v2.onrender.com
"""

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CREDS = ROOT / "reports" / "local" / "dev-test-accounts.txt"
results: list[tuple[str, bool]] = []


def load_accounts() -> dict:
    accounts = {}
    for line in CREDS.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) >= 9 and parts[1] == "business":
            accounts[parts[0]] = {"email": parts[6], "password": parts[8], "business": parts[2]}
    return accounts


class Api:
    def __init__(self, base: str):
        if not base.startswith("https://"):
            raise ValueError("HTTPS URL required")
        self.base = base.rstrip("/")

    def call(self, method, path, body=None, token=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)  # noqa: S310
        try:
            with urllib.request.urlopen(req, timeout=90) as r:  # noqa: S310 - https enforced above
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"null")


def check(label: str, ok: bool, detail: str = "") -> bool:
    results.append((label, ok))
    print(f"   {'PASS' if ok else 'FAIL'}  {label}{('  [' + detail + ']') if detail and not ok else ''}")
    return ok


def main(base: str) -> int:
    api = Api(base)
    acc = load_accounts()
    print(f"End-to-end against {api.base}")

    def login(key):
        s, b = api.call("POST", "/api/v1/auth/login", {"email": acc[key]["email"], "password": acc[key]["password"]})
        return s, b

    # ---------------- Authentication ----------------
    print("Authentication:")
    s, b = login("owner_a")
    check(
        "Owner A login → 200 with tokens", s == 200 and b["data"]["access_token"] and b["data"]["refresh_token"], str(s)
    )
    owner_a = b["data"]
    tenant_a = owner_a["user"]["tenant_id"]
    check("login reports role ['owner'] and the business id", owner_a["user"]["roles"] == ["owner"] and tenant_a)
    s, b = api.call("GET", "/api/v1/auth/me", token=owner_a["access_token"])
    check("GET /auth/me → same user, role and business", s == 200 and b["data"]["tenant_id"] == tenant_a)
    s, b = api.call("POST", "/api/v1/auth/refresh", {"refresh_token": owner_a["refresh_token"]})
    check(
        "refresh → 200 with NEW tokens (rotation)",
        s == 200 and b["data"]["refresh_token"] != owner_a["refresh_token"],
        str(s),
    )
    rotated = b["data"]
    s, _ = api.call("GET", "/api/v1/properties", token=rotated["access_token"])
    check("refreshed access token works", s == 200, str(s))
    s, b = api.call("POST", "/api/v1/auth/login", {"email": acc["owner_a"]["email"], "password": "wrong-password-123"})
    check("wrong password → 401 Login failed.", s == 401 and b["message"] == "Login failed.")
    s, b = api.call("GET", "/api/v1/properties")
    check("no token → 401 Authentication required.", s == 401 and b["message"] == "Authentication required.")
    s, b = api.call("GET", "/api/v1/properties", token="not.a.valid.token")  # noqa: S106 - deliberately invalid token
    check("bad token → 401 Authentication failed.", s == 401 and b["message"] == "Authentication failed.")
    s, b = api.call("POST", "/api/v1/properties", {"tenant_id": tenant_a}, token=rotated["access_token"])
    check("invalid body → 422 Request validation failed.", s == 422 and b["message"] == "Request validation failed.")
    tok_a = rotated["access_token"]

    # ---------------- Owner A: full property structure ----------------
    print("Owner A – property, building, floor, room, bed (create / list / get / edit / delete):")
    prop = {
        "tenant_id": tenant_a,
        "property_name": "ZZ DEV TEST Residency",
        "property_code": "ZZ-E2E-A1",
        "address": "1 Test Road",
        "city": "Vadodara",
        "state": "Gujarat",
        "pincode": "390001",
        "property_type": "Boys PG",
    }
    s, b = api.call("POST", "/api/v1/properties", prop, token=tok_a)
    check("create property", s == 200, str(s))
    pid = b["data"]["id"]
    s, b = api.call("GET", "/api/v1/properties", token=tok_a)
    check("property appears in list", s == 200 and any(p["id"] == pid for p in b["data"]))
    s, b = api.call("GET", f"/api/v1/properties?id={pid}", token=tok_a)
    check("get property by id", s == 200 and b["data"]["property_code"] == "ZZ-E2E-A1")
    s, b = api.call(
        "POST",
        "/api/v1/properties",
        {**prop, "id": pid, "property_name": "ZZ DEV TEST Residency (edited)", "property_type": "Co-living PG"},
        token=tok_a,
    )
    check(
        "edit property",
        s == 200 and b["data"]["property_name"].endswith("(edited)") and b["data"]["property_type"] == "Co-living PG",
    )
    s, b = api.call(
        "POST",
        "/api/v1/buildings",
        {"property_id": pid, "building_name": "Block A", "building_code": "A", "total_floors": 2},
        token=tok_a,
    )
    check("create building", s == 200, str(s))
    bid = b["data"]["id"]
    s, b = api.call(
        "POST",
        "/api/v1/floors",
        {"building_id": bid, "floor_number": 1, "floor_name": "First", "total_rooms": 2},
        token=tok_a,
    )
    check("create floor", s == 200, str(s))
    fid = b["data"]["id"]
    s, b = api.call(
        "POST",
        "/api/v1/rooms",
        {"floor_id": fid, "room_number": "101", "room_type": "Double", "capacity": 2, "monthly_rent": "8000"},
        token=tok_a,
    )
    check("create room (rent as text)", s == 200, str(s))
    rid = b["data"]["id"]
    bed_ids = []
    for n, status in (("101-A", "occupied"), ("101-B", "available")):
        s, b = api.call(
            "POST",
            "/api/v1/beds",
            {"room_id": rid, "bed_number": n, "bed_type": "Single", "monthly_rent": 4000, "status": status},
            token=tok_a,
        )
        bed_ids.append(b["data"]["id"] if s == 200 else None)
    check("create 2 beds", all(bed_ids))
    for path, expected in (("buildings", 1), ("floors", 1), ("rooms", 1), ("beds", 2)):
        s, b = api.call("GET", f"/api/v1/{path}", token=tok_a)
        mine = [r for r in b["data"] if r["id"] in {bid, fid, rid, *bed_ids}]
        check(f"list {path} shows the new record(s)", s == 200 and len(mine) == expected)
    s, b = api.call(
        "POST",
        "/api/v1/beds",
        {
            "id": bed_ids[1],
            "room_id": rid,
            "bed_number": "101-B",
            "bed_type": "Single",
            "monthly_rent": 4000,
            "status": "maintenance",
        },
        token=tok_a,
    )
    check("edit bed status → maintenance", s == 200 and b["data"]["status"] == "maintenance")
    s, b = api.call(
        "POST",
        "/api/v1/beds",
        {"room_id": rid, "bed_number": "X", "bed_type": "Single", "monthly_rent": 1, "status": "broken"},
        token=tok_a,
    )
    check("invalid bed status rejected (422)", s == 422)
    s, b = api.call("POST", "/api/v1/properties", prop, token=tok_a)
    check("duplicate property code rejected (409)", s == 409)
    s, b = api.call("DELETE", f"/api/v1/properties/{pid}", token=tok_a)
    check(
        "delete property with buildings blocked (409 'Remove its buildings first.')",
        s == 409 and b["errorMessage"] == "Remove its buildings first.",
    )

    # ---------------- Manager A ----------------
    print("Manager A (same business, separate login):")
    s, b = login("manager_a")
    check("Manager A login → role ['manager']", s == 200 and b["data"]["user"]["roles"] == ["manager"])
    tok_m = b["data"]["access_token"]
    s, b = api.call("GET", "/api/v1/properties", token=tok_m)
    check("manager sees the business's properties", s == 200 and any(p["id"] == pid for p in b["data"]))
    s, b = api.call(
        "POST",
        "/api/v1/properties",
        {**prop, "property_code": "ZZ-E2E-M1", "property_name": "ZZ DEV TEST Manager PG"},
        token=tok_m,
    )
    check("manager creates a property", s == 200, str(s))
    mpid = b["data"]["id"]
    s, b = api.call(
        "POST", "/api/v1/properties", {**prop, "id": mpid, "property_code": "ZZ-E2E-M1", "city": "Surat"}, token=tok_m
    )
    check("manager edits it", s == 200 and b["data"]["city"] == "Surat")
    s, b = api.call("DELETE", f"/api/v1/properties/{mpid}", token=tok_m)
    check("manager deletes it", s == 200)
    s, b = api.call("POST", "/api/v1/roles", {"name": "zz-should-not-exist"}, token=tok_m)
    check("manager cannot create roles (403, super admin only)", s == 403)
    s, b = api.call("DELETE", f"/api/v1/tenants/{tenant_a}", token=tok_m)
    check("manager cannot delete the business (403)", s == 403)

    # ---------------- Owner B isolation ----------------
    print("Owner B must not reach Business A's data:")
    s, b = login("owner_b")
    check("Owner B login", s == 200)
    tok_b, tenant_b = b["data"]["access_token"], b["data"]["user"]["tenant_id"]
    check("Owner B is in a different business", tenant_b != tenant_a)
    for path, rec in (("properties", pid), ("buildings", bid), ("floors", fid), ("rooms", rid), ("beds", bed_ids[0])):
        s1, b1 = api.call("GET", f"/api/v1/{path}", token=tok_b)
        s2, _ = api.call("GET", f"/api/v1/{path}?id={rec}", token=tok_b)
        s3, _ = api.call("DELETE", f"/api/v1/{path}/{rec}", token=tok_b)
        check(
            f"{path}: hidden from B's list, ?id= 404, delete 404",
            s1 == 200 and all(r["id"] != rec for r in b1["data"]) and s2 == 404 and s3 == 404,
            f"{s1}/{s2}/{s3}",
        )
    s, _ = api.call("POST", "/api/v1/properties", {**prop, "id": pid}, token=tok_b)
    check("B cannot edit A's property (404)", s == 404)
    s, _ = api.call("POST", "/api/v1/properties", {**prop, "property_code": "ZZ-HACK"}, token=tok_b)
    check("B cannot create a property in A's business (403)", s == 403)
    s, _ = api.call(
        "POST",
        "/api/v1/buildings",
        {"property_id": pid, "building_name": "X", "building_code": "X", "total_floors": 1},
        token=tok_b,
    )
    check("B cannot add a building under A's property (404)", s == 404)
    s, b = api.call("GET", "/api/v1/tenants", token=tok_b)
    check("B sees only its own business", s == 200 and [t["id"] for t in b["data"]] == [tenant_b])
    s, b = api.call("GET", "/api/v1/users", token=tok_b)
    check("B sees only its own users", s == 200 and all(u["tenant_id"] == tenant_b for u in b["data"]))

    # ---------------- Unsupported role ----------------
    print("Unsupported role (accountant):")
    s, b = login("accountant_a")
    check("accountant can sign in (role ['accountant'])", s == 200 and b["data"]["user"]["roles"] == ["accountant"])
    tok_x = b["data"]["access_token"]
    for path in ("properties", "buildings", "beds", "users", "user-roles"):
        s, _ = api.call("GET", f"/api/v1/{path}", token=tok_x)
        check(f"accountant GET /{path} → 403", s == 403, str(s))
    s, _ = api.call("POST", "/api/v1/properties", {**prop, "property_code": "ZZ-ACC"}, token=tok_x)
    check("accountant create property → 403", s == 403)

    # ---------------- Clean up Owner A's structure (via the API) ----------------
    print("Delete Owner A's test structure (reverse order) and logout:")
    ok = all(api.call("DELETE", f"/api/v1/beds/{x}", token=tok_a)[0] == 200 for x in bed_ids)
    ok &= api.call("DELETE", f"/api/v1/rooms/{rid}", token=tok_a)[0] == 200
    ok &= api.call("DELETE", f"/api/v1/floors/{fid}", token=tok_a)[0] == 200
    ok &= api.call("DELETE", f"/api/v1/buildings/{bid}", token=tok_a)[0] == 200
    ok &= api.call("DELETE", f"/api/v1/properties/{pid}", token=tok_a)[0] == 200
    check("delete beds → room → floor → building → property", ok)
    s, _ = api.call("GET", f"/api/v1/properties?id={pid}", token=tok_a)
    check("deleted property no longer visible (404)", s == 404)
    s, _ = api.call("POST", "/api/v1/auth/logout", {"refresh_token": rotated["refresh_token"]})
    check("logout → 200", s == 200)
    s, b = api.call("POST", "/api/v1/auth/refresh", {"refresh_token": rotated["refresh_token"]})
    check("refresh after logout → 401", s == 401 and b["message"] == "Token refresh failed.")
    s, b = api.call("POST", "/api/v1/auth/logout", {"refresh_token": rotated["refresh_token"]})
    check(
        "second logout → 401 'already revoked'",
        s == 401 and b["errorMessage"] == "Refresh token is invalid or already revoked.",
    )
    # Reusing a rotated (old) refresh token revokes that user's sessions — done last, on Owner B.
    s, b = login("owner_b")
    first = b["data"]["refresh_token"]
    api.call("POST", "/api/v1/auth/refresh", {"refresh_token": first})
    s, _ = api.call("POST", "/api/v1/auth/refresh", {"refresh_token": first})
    check("reused old refresh token → 401 (theft protection)", s == 401)

    failed = [label for label, ok in results if not ok]
    print(f"RESULT: {len(results) - len(failed)}/{len(results)} passed" + (f"; FAILED: {failed}" if failed else ""))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "https://pg-erp-api-v2.onrender.com"))
