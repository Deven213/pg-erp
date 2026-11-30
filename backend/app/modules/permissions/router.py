from app.api.deps import get_principal, require_super_admin
from app.common.crud import build_crud_router
from app.modules.permissions.service import SPEC

router = build_crud_router(
    SPEC,
    prefix="/permissions",
    tag="Permissions",
    path_param="permission_id",
    read_dep=get_principal,
    write_dep=require_super_admin,
    delete_dep=require_super_admin,
)
