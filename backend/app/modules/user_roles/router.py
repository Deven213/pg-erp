from app.api.deps import require_manager
from app.common.crud import build_crud_router
from app.modules.user_roles.service import SPEC

router = build_crud_router(
    SPEC,
    prefix="/user-roles",
    tag="User roles",
    path_param="record_id",
    read_dep=require_manager,
    write_dep=require_manager,
    delete_dep=require_manager,
)
