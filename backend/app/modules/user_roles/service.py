"""Role assignments within a business. Managers assign roles to their own users only;
only super admins can grant the super_admin role."""

from app.common.crud import CrudService, ResourceSpec
from app.common.scoping import check_tenant_write, restrict
from app.core.exceptions import Forbidden, NotFound
from app.core.permissions import SUPER_ADMIN, normalise_role
from app.modules.roles.models import Role
from app.modules.user_roles.models import UserRole
from app.modules.user_roles.schemas import UserRoleOut, UserRoleUpsert
from app.modules.users import service as users
from app.modules.users.models import User


def guard(db, principal, data, existing):
    check_tenant_write(db, principal, data, existing)
    user_id = data.get("user_id", existing.user_id if existing else None)
    tenant_id = data.get("tenant_id", existing.tenant_id if existing else None)
    if "user_id" in data:
        CrudService(users.SPEC, db, principal).get(user_id)  # 404 if not the caller's user
    user = db.get(User, user_id)
    if user is None or user.tenant_id != tenant_id:
        raise NotFound("The user was not found in this business.")
    role = db.get(Role, data.get("role_id", existing.role_id if existing else None))
    if role is None or role.is_deleted:
        raise NotFound("The role was not found.")
    if normalise_role(role.name) == SUPER_ADMIN and not principal.is_super_admin:
        raise Forbidden("Only platform administrators can grant this role.")


def delete_guard(db, principal, obj):
    if obj.user_id == principal.user_id and not principal.is_super_admin:
        raise Forbidden("You cannot remove your own role.")


SPEC: ResourceSpec[UserRole] = ResourceSpec(
    model=UserRole,
    upsert_schema=UserRoleUpsert,
    out_schema=UserRoleOut,
    singular="User role",
    plural="User roles",
    scope=lambda stmt, p: restrict(stmt, p, UserRole.tenant_id),
    guard=guard,
    delete_guard=delete_guard,
)
