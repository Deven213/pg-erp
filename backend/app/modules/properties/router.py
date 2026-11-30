from app.api.deps import require_manager
from app.common.crud import build_crud_router
from app.modules.properties.service import SPEC

router = build_crud_router(
    SPEC,
    prefix="/properties",
    tag="Property & Building Management",
    path_param="record_id",
    read_dep=require_manager,
    write_dep=require_manager,
    delete_dep=require_manager,
)
