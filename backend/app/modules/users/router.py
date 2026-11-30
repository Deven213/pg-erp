from app.api.deps import require_manager
from app.common.crud import build_crud_router
from app.modules.users.service import SPEC

router = build_crud_router(
    SPEC,
    prefix="/users",
    tag="Users",
    path_param="user_id",
    read_dep=require_manager,
    write_dep=require_manager,
    delete_dep=require_manager,
)
