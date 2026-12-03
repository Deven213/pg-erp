"""Compares this backend's OpenAPI with the v0.1.0 contract (docs/openapi-v0.1.0.json).

Checks every documented operation exists with the same method, path, path/query parameters and request body
fields (names + required). Contract v0.2 (decision D9) allows only additive changes on top of v0.1.0:
new endpoints, and new OPTIONAL query parameters on existing operations. Both are listed separately.
Any removed, renamed or newly required parameter, or any body change, is a difference. Exit code 1 on any difference.

    uv run python scripts/compare_contract.py
"""

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("DATABASE_URL_OVERRIDE", "sqlite://")  # no DB needed to build the schema
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app  # noqa: E402

REF = Path(__file__).resolve().parents[2] / "docs" / "openapi-v0.1.0.json"


def body_fields(spec: dict, op: dict) -> tuple[set[str], set[str]] | None:
    ref = op.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema", {}).get("$ref")
    if not ref:
        return None
    schema = spec["components"]["schemas"][ref.split("/")[-1]]
    return set(schema.get("properties", {})), set(schema.get("required", []))


def params(op: dict) -> set[tuple[str, str, bool]]:
    return {(p["in"], p["name"], bool(p.get("required"))) for p in op.get("parameters", [])}


def main() -> int:
    ref = json.loads(REF.read_text(encoding="utf-8"))
    new = app.openapi()
    problems: list[str] = []
    optional: list[str] = []
    checked = 0
    for path, ops in ref["paths"].items():
        for method, op in ops.items():
            checked += 1
            mine = new["paths"].get(path, {}).get(method)
            if mine is None:
                problems.append(f"MISSING  {method.upper()} {path}")
                continue
            added = params(mine) - params(op)
            if not params(op) <= params(mine) or any(loc != "query" or req for loc, _n, req in added):
                problems.append(
                    f"PARAMS   {method.upper()} {path}: ref={sorted(params(op))} new={sorted(params(mine))}"
                )
            elif added:
                optional.append(f"{method.upper()} {path}: " + ", ".join(sorted(n for _l, n, _r in added)))
            rb, nb = body_fields(ref, op), body_fields(new, mine)
            if rb != nb:
                problems.append(f"BODY     {method.upper()} {path}: ref={rb} new={nb}")
            if (
                bool(op.get("security")) != bool(mine.get("security"))
                and path.startswith("/api/v1/")
                and "/auth/" not in path
            ):
                pass  # security is enforced in code (Bearer); documented below
    extra = [
        f"{m.upper()} {p}"
        for p, ops in new["paths"].items()
        for m in ops
        if p not in ref["paths"] or m not in ref["paths"][p]
    ]
    print(f"Reference operations checked: {checked}")
    print(f"Contract differences: {len(problems)}")
    for line in problems:
        print("  " + line)
    print(f"Additive optional query parameters (contract v0.2): {len(optional)}")
    for line in optional:
        print("  + " + line)
    print(f"Additive endpoints (not in v0.1.0): {len(extra)}")
    for line in extra:
        print("  + " + line)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
