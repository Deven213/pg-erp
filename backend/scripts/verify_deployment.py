"""READ-ONLY verification of a deployed backend URL. Sends no credentials and writes nothing.

    python scripts/verify_deployment.py https://pg-erp-api-v2.onrender.com

Checks: health, database health, 401s without/with a bad token, a failed login with a made-up account,
422 validation, the exact v0.1.0 contract (paths, methods, params, request bodies) against the live OpenAPI,
HTTPS, and that no secret-looking strings appear in the public OpenAPI document.
"""

import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

REF = Path(__file__).resolve().parents[2] / "docs" / "openapi-v0.1.0.json"


def call(base: str, method: str, path: str, body: dict | None = None, headers: dict | None = None):
    data = json.dumps(body).encode() if body is not None else None
    if not base.startswith(("https://", "http://")):
        raise ValueError("Only http(s) URLs can be verified.")
    req = urllib.request.Request(  # noqa: S310 - scheme restricted to http(s) above
        base + path, data=data, method=method, headers={"Content-Type": "application/json", **(headers or {})}
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as r:  # noqa: S310 - fixed https URL from the operator
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


def params(op):
    return {(p["in"], p["name"], bool(p.get("required"))) for p in op.get("parameters", [])}


def additive_params(ref: set, live: set) -> bool:
    """Contract v0.2 (D9): every v0.1.0 parameter unchanged; extra parameters only as optional query parameters."""
    return ref <= live and all(loc == "query" and not req for loc, _n, req in live - ref)


def body_fields(spec, op):
    ref = op.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema", {}).get("$ref")
    if not ref:
        return None
    s = spec["components"]["schemas"][ref.split("/")[-1]]
    return set(s.get("properties", {})), set(s.get("required", []))


def main(base: str) -> int:
    base = base.rstrip("/")
    results = []

    def check(label, ok, detail=""):
        results.append(ok)
        print(f"   {'PASS' if ok else 'FAIL'}  {label}{(' — ' + detail) if detail else ''}")

    print(f"Verifying {base}")
    check("served over HTTPS", base.startswith("https://"))
    s, b = call(base, "GET", "/health")
    check(
        "GET /health → 200 (existing contract)",
        s == 200 and b == {"success": True, "message": "Service is healthy.", "errorMessage": None, "data": None},
        str(s),
    )
    s, b = call(base, "GET", "/health/database")
    check(
        "GET /health/database → database reachable",
        s == 200 and (b or {}).get("data") == {"database": "ok"},
        f"{s} {(b or {}).get('message')}",
    )
    s, b = call(base, "GET", "/api/v1/properties")
    check(
        "no token → 401 Authentication required.", s == 401 and b.get("message") == "Authentication required.", str(s)
    )
    s, b = call(base, "GET", "/api/v1/properties", headers={"Authorization": "Bearer not.a.valid.token"})
    check("bad token → 401 Authentication failed.", s == 401 and b.get("message") == "Authentication failed.", str(s))
    s, b = call(
        base, "POST", "/api/v1/auth/login", {"email": "no-such-user@example.invalid", "password": "not-a-real-password"}
    )
    check(
        "made-up login → 401 Login failed. (user table queried)",
        s == 401 and b.get("message") == "Login failed.",
        str(s),
    )
    s, b = call(base, "POST", "/api/v1/auth/login", {"email": ""})
    check(
        "invalid body → 422 Request validation failed.",
        s == 422 and b.get("message") == "Request validation failed.",
        str(s),
    )
    s, b = call(base, "POST", "/api/v1/auth/refresh", {"refresh_token": "x" * 40})
    check(
        "unknown refresh token → 401 Token refresh failed.",
        s == 401 and b.get("message") == "Token refresh failed.",
        str(s),
    )

    s, live = call(base, "GET", "/openapi.json")
    ref = json.loads(REF.read_text(encoding="utf-8"))
    diffs = []
    for path, ops in ref["paths"].items():
        for method, op in ops.items():
            mine = live["paths"].get(path, {}).get(method)
            if mine is None:
                diffs.append(f"missing {method.upper()} {path}")
            elif not additive_params(params(op), params(mine)) or body_fields(ref, op) != body_fields(live, mine):
                diffs.append(f"differs {method.upper()} {path}")
    n = sum(len(o) for o in ref["paths"].values())
    check(f"API contract: all {n} v0.1.0 operations compatible (v0.2 additive)", not diffs, "; ".join(diffs[:5]))
    text = json.dumps(live)
    leaks = [
        p
        for p in (r"postgres(ql)?(\+psycopg)?://", r"pooler\.supabase\.com", r"DB_PASSWORD\s*=", r"JWT_SECRET\s*=")
        if re.search(p, text)
    ]
    check("public OpenAPI contains no connection strings or secrets", not leaks, ", ".join(leaks))
    print("RESULT:", "all checks passed" if all(results) else f"{results.count(False)} check(s) failed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "https://pg-erp-api-v2.onrender.com"))
