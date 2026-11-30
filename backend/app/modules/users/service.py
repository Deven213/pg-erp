"""Users of a business (owner, staff, residents). Managers see only their own business's users."""

from datetime import UTC, datetime

from sqlalchemy import update

from app.common.crud import ResourceSpec
from app.common.scoping import check_tenant_write, restrict
from app.core.exceptions import Conflict, Forbidden, Invalid
from app.core.security import hash_password
from app.modules.auth.models import AuthSession
from app.modules.users.models import User
from app.modules.users.repository import UserRepository
from app.modules.users.schemas import UserOut, UserUpsert


def guard(db, principal, data, existing):
    check_tenant_write(db, principal, data, existing)
    repo = UserRepository(db)
    exclude = existing.id if existing else None
    if existing is None and not data.get("password"):
        raise Invalid("A password is required for a new user.")
    if "email" in data and repo.value_taken(User.email, data["email"], exclude):
        raise Conflict("A user with this email already exists.")
    if "mobile_number" in data and repo.value_taken(User.mobile_number, data["mobile_number"], exclude):
        raise Conflict("A user with this mobile number already exists.")
    if existing is not None and existing.id == principal.user_id and data.get("is_active") is False:
        raise Forbidden("You cannot deactivate your own account.")


def prepare(data, existing):
    if "email" in data:
        data["email"] = data["email"].strip().lower()
    password = data.pop("password", None)
    if password:
        data["password_hash"] = hash_password(password)
    return data


def delete_guard(db, principal, obj):
    if obj.id == principal.user_id:
        raise Forbidden("You cannot delete your own account.")
    # A deleted user must not stay signed in anywhere.
    db.execute(
        update(AuthSession)
        .where(AuthSession.user_id == obj.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


SPEC: ResourceSpec[User] = ResourceSpec(
    model=User,
    upsert_schema=UserUpsert,
    out_schema=UserOut,
    singular="User",
    plural="Users",
    scope=lambda stmt, p: restrict(stmt, p, User.tenant_id),
    guard=guard,
    prepare=prepare,
    delete_guard=delete_guard,
    order_by=[User.full_name],
)
