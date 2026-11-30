from app.common.crud import ResourceSpec
from app.modules.permissions.models import Permission
from app.modules.permissions.schemas import PermissionOut, PermissionUpsert
from app.modules.role_permissions.models import RolePermission

SPEC: ResourceSpec[Permission] = ResourceSpec(
    model=Permission,
    upsert_schema=PermissionUpsert,
    out_schema=PermissionOut,
    singular="Permission",
    children=[(RolePermission.permission_id, "role permissions")],
    plural="Permissions",
    order_by=[Permission.module, Permission.permission_key],
)
