"""READ-ONLY fingerprint of every row that does NOT belong to the "ZZ DEV TEST" businesses.

Take one before and one after a test run or migration and compare: identical fingerprints prove that no real
business, user, role or structure record changed. Prints counts and short hashes only (no data).

    python scripts/snapshot_real_data.py save before
    python scripts/snapshot_real_data.py save after
    python scripts/snapshot_real_data.py compare before after

Snapshots go to reports/local/ (git-ignored). auth_sessions of real users can change legitimately when a real
user signs in (e.g. through the old backend); that is reported separately.
"""

import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from app.core.database import get_session_factory  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dev_test_accounts import test_tenant_ids  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "reports" / "local"
REAL_PROPS = "(SELECT id FROM properties WHERE tenant_id <> ALL(:t))"
REAL_BLDG = f"(SELECT id FROM buildings WHERE property_id IN {REAL_PROPS})"  # noqa: S608 - fixed SQL, no input
REAL_FLOOR = f"(SELECT id FROM floors WHERE building_id IN {REAL_BLDG})"  # noqa: S608 - fixed SQL, no input
REAL_ROOM = f"(SELECT id FROM rooms WHERE floor_id IN {REAL_FLOOR})"  # noqa: S608 - fixed SQL, no input
WHERE = {
    "tenants": "id <> ALL(:t)",
    "users": "tenant_id <> ALL(:t)",
    "user_roles": "tenant_id <> ALL(:t)",
    "auth_sessions": "user_id IN (SELECT id FROM users WHERE tenant_id <> ALL(:t))",
    "roles": "true",
    "permissions": "true",
    "role_permissions": "true",
    "properties": "tenant_id <> ALL(:t)",
    "buildings": f"property_id IN {REAL_PROPS}",
    "floors": f"building_id IN {REAL_BLDG}",
    "rooms": f"floor_id IN {REAL_FLOOR}",
    "beds": f"room_id IN {REAL_ROOM}",
    "room_amenities": f"room_id IN {REAL_ROOM}",
    "alembic_version": "true",
}


def snapshot() -> dict:
    db = get_session_factory()()
    try:
        db.execute(text("SET TRANSACTION READ ONLY"))
        test_ids = [str(i) for i in test_tenant_ids(db)]
        result = {}
        for table, where in WHERE.items():
            order = "version_num" if table == "alembic_version" else "id"
            rows = db.execute(
                text(f"SELECT x::text FROM {table} x WHERE {where} ORDER BY {order}"),  # noqa: S608 - fixed names
                {"t": test_ids},
            ).scalars()
            digest = hashlib.sha256()
            count = 0
            for row in rows:
                digest.update(row.encode())
                count += 1
            result[table] = {"rows": count, "sha256": digest.hexdigest()}
        db.rollback()
        return result
    finally:
        db.close()


def main(argv: list[str]) -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    if len(argv) == 2 and argv[0] == "save":
        snap = snapshot()
        (OUT / f"real-data-{argv[1]}.json").write_text(json.dumps(snap, indent=1), encoding="utf-8")
        for table, v in snap.items():
            print(f"   {table:16} rows={v['rows']:<4} sha256={v['sha256'][:12]}")
        return 0
    if len(argv) == 3 and argv[0] == "compare":
        a = json.loads((OUT / f"real-data-{argv[1]}.json").read_text(encoding="utf-8"))
        b = json.loads((OUT / f"real-data-{argv[2]}.json").read_text(encoding="utf-8"))
        changed = [t for t in a if a[t] != b.get(t)]
        for table in a:
            mark = "CHANGED " if table in changed else "same    "
            print(f"   {mark} {table}  rows {a[table]['rows']} → {b[table]['rows']}")
        data_changed = [t for t in changed if t != "auth_sessions"]
        print("RESULT:", "real data unchanged" if not data_changed else f"CHANGED: {', '.join(data_changed)}")
        if "auth_sessions" in changed:
            print("NOTE: real users' sign-in sessions changed (a real user signed in meanwhile); no business data.")
        return 1 if data_changed else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
