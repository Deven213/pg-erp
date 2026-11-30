from app.common.crud import ResourceSpec
from app.modules.permissions.models import Permission
from app.modules.permissions.schemas import PermissionOut, PermissionUpsert

SPEC: ResourceSpec[Permission] = ResourceSpec(
    model=Permission,
    upsert_schema=PermissionUpsert,
    out_schema=PermissionOut,
    singular="Permission",
    plural="Permissions",
    order_by=[Permission.module, Permission.permission_key],
)
