"""Platform-wide roles: readable by any signed-in user, changed only by super admins."""

from app.common.crud import ResourceSpec
from app.modules.role_permissions.models import RolePermission
from app.modules.roles.models import Role
from app.modules.roles.schemas import RoleOut, RoleUpsert
from app.modules.user_roles.models import UserRole

SPEC: ResourceSpec[Role] = ResourceSpec(
    model=Role,
    upsert_schema=RoleUpsert,
    out_schema=RoleOut,
    singular="Role",
    children=[(UserRole.role_id, "user role assignments"), (RolePermission.role_id, "role permissions")],
    plural="Roles",
    order_by=[Role.name],
)
