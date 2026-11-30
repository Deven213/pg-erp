"""Test setup: an in-memory SQLite database (never Supabase) and seeded businesses, roles and users."""

import os
import uuid

os.environ["DATABASE_URL_OVERRIDE"] = "sqlite://"
os.environ["JWT_SECRET"] = "test-secret-" + "x" * 40
os.environ["ENVIRONMENT"] = "test"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.database import get_engine, get_session_factory, reset_engine  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models import Base, Role, Tenant, User, UserRole  # noqa: E402

PASSWORD = "Str0ng-Passw0rd!"


@pytest.fixture()
def app_client():
    get_settings.cache_clear()
    reset_engine()
    Base.metadata.create_all(get_engine())
    from app.main import create_app

    with TestClient(create_app()) as client:
        yield client
    Base.metadata.drop_all(get_engine())
    reset_engine()


@pytest.fixture()
def db(app_client):
    session = get_session_factory()()
    yield session
    session.close()


class World:
    """Two businesses (A, B), each with an owner; a resident in A; a platform super admin."""

    def __init__(self, db):
        self.db = db
        # The roles that exist in Supabase today, plus resident (planned) for access tests.
        names = ("owner", "manager", "accountant", "caretaker", "super_admin", "resident")
        self.roles = {name: Role(name=name) for name in names}
        db.add_all(self.roles.values())
        self.tenant_a = Tenant(business_name="Sunrise PG", owner_name="Owner A", email="a@example.com")
        self.tenant_b = Tenant(business_name="Lotus PG", owner_name="Owner B", email="b@example.com")
        self.platform = Tenant(business_name="Platform", owner_name="Ops", email="ops@example.com")
        db.add_all([self.tenant_a, self.tenant_b, self.platform])
        db.flush()
        self.owner_a = self._user(self.tenant_a, "owner.a@example.com", "owner")
        self.owner_b = self._user(self.tenant_b, "owner.b@example.com", "owner")
        self.resident_a = self._user(self.tenant_a, "resident.a@example.com", "resident")
        self.super_admin = self._user(self.platform, "root@example.com", "super_admin")
        db.commit()

    _n = 0

    def _user(self, tenant, email, role):
        World._n += 1
        user = User(
            tenant_id=tenant.id,
            full_name=email.split("@")[0],
            email=email,
            mobile_number=f"98000{len(self.db.new) + self._n:05d}",
            password_hash=hash_password(PASSWORD),
        )
        self.db.add(user)
        self.db.flush()
        self.db.add(UserRole(user_id=user.id, role_id=self.roles[role].id, tenant_id=tenant.id))
        return user


@pytest.fixture()
def world(db):
    return World(db)


def login(client, email, password=PASSWORD):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def auth(client, email):
    res = login(client, email)
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['data']['access_token']}"}


def property_body(tenant_id, code="P-1", **extra):
    body = {
        "tenant_id": str(tenant_id),
        "property_name": "Sunrise Residency",
        "property_code": code,
        "address": "14 Shreeji Society",
        "city": "Vadodara",
        "state": "Gujarat",
        "pincode": "390007",
        "property_type": "Boys PG",
    }
    body.update(extra)
    return body


def new_id() -> str:
    return str(uuid.uuid4())
