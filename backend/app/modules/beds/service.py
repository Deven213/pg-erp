"""Beds belong to a room; isolation follows bed → room → … → business.

Occupancy rules (no overlapping stays) will live here once resident stays exist (Phase 9).
"""

from app.common.crud import CrudService, ResourceSpec
from app.common.scoping import require_parent, restrict
from app.modules.beds.models import Bed
from app.modules.beds.schemas import BedOut, BedUpsert
from app.modules.properties.models import Property
from app.modules.rooms import service as rooms
from app.modules.rooms.models import Room


def scope(stmt, principal):
    return restrict(
        rooms.join_to_property(stmt.join(Room, Bed.room_id == Room.id).where(Room.is_deleted.is_(False))),
        principal,
        Property.tenant_id,
    )


def guard(db, principal, data, existing):
    require_parent(CrudService(rooms.SPEC, db, principal), data.get("room_id"), "room")


SPEC: ResourceSpec[Bed] = ResourceSpec(
    model=Bed,
    upsert_schema=BedUpsert,
    out_schema=BedOut,
    singular="Bed",
    plural="Beds",
    scope=scope,
    guard=guard,
    order_by=[Bed.bed_number],
)
