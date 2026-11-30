from app.api.deps import get_principal, require_super_admin
from app.common.crud import build_crud_router
from app.modules.role_permissions.service import SPEC

router = build_crud_router(
    SPEC,
    prefix="/role-permissions",
    tag="Role permissions",
    path_param="record_id",
    read_dep=get_principal,
    write_dep=require_super_admin,
    delete_dep=require_super_admin,
)
