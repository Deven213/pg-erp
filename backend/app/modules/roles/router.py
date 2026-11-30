from app.api.deps import get_principal, require_super_admin
from app.common.crud import build_crud_router
from app.modules.roles.service import SPEC

router = build_crud_router(
    SPEC,
    prefix="/roles",
    tag="Roles",
    path_param="role_id",
    read_dep=get_principal,
    write_dep=require_super_admin,
    delete_dep=require_super_admin,
)
