from app.common.crud import ResourceSpec
from app.core.exceptions import NotFound
from app.modules.permissions.models import Permission
from app.modules.role_permissions.models import RolePermission
from app.modules.role_permissions.schemas import RolePermissionOut, RolePermissionUpsert
from app.modules.roles.models import Role


def guard(db, principal, data, existing):
    if "role_id" in data and db.get(Role, data["role_id"]) is None:
        raise NotFound("The role was not found.")
    if "permission_id" in data and db.get(Permission, data["permission_id"]) is None:
        raise NotFound("The permission was not found.")


SPEC: ResourceSpec[RolePermission] = ResourceSpec(
    model=RolePermission,
    upsert_schema=RolePermissionUpsert,
    out_schema=RolePermissionOut,
    singular="Role permission",
    plural="Role permissions",
    guard=guard,
)
