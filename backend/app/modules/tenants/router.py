from app.api.deps import get_principal, require_manager, require_super_admin
from app.common.crud import build_crud_router
from app.modules.tenants.service import SPEC

router = build_crud_router(
    SPEC,
    prefix="/tenants",
    tag="Tenants",
    path_param="tenant_id",
    read_dep=get_principal,
    write_dep=require_manager,
    delete_dep=require_super_admin,
)
