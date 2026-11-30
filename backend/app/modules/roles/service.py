"""Platform-wide roles: readable by any signed-in user, changed only by super admins."""

from app.common.crud import ResourceSpec
from app.modules.roles.models import Role
from app.modules.roles.schemas import RoleOut, RoleUpsert

SPEC: ResourceSpec[Role] = ResourceSpec(
    model=Role, upsert_schema=RoleUpsert, out_schema=RoleOut, singular="Role", plural="Roles", order_by=[Role.name]
)
