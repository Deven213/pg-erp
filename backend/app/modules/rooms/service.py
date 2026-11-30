"""Rooms belong to a floor; isolation follows room → floor → building → property → business."""

from app.common.crud import CrudService, ResourceSpec
from app.common.scoping import require_parent, restrict
from app.modules.beds.models import Bed
from app.modules.buildings.models import Building
from app.modules.floors import service as floors
from app.modules.floors.models import Floor
from app.modules.properties.models import Property
from app.modules.room_amenities.models import RoomAmenity
from app.modules.rooms.models import Room
from app.modules.rooms.schemas import RoomOut, RoomUpsert


def join_to_property(stmt):
    """Shared by beds and amenities: room → floor → building → property."""
    return (
        stmt.join(Floor, Room.floor_id == Floor.id)
        .join(Building, Floor.building_id == Building.id)
        .join(Property, Building.property_id == Property.id)
        .where(Floor.is_deleted.is_(False), Building.is_deleted.is_(False), Property.is_deleted.is_(False))
    )


def scope(stmt, principal):
    return restrict(join_to_property(stmt), principal, Property.tenant_id)


def guard(db, principal, data, existing):
    require_parent(CrudService(floors.SPEC, db, principal), data.get("floor_id"), "floor")


SPEC: ResourceSpec[Room] = ResourceSpec(
    model=Room,
    upsert_schema=RoomUpsert,
    out_schema=RoomOut,
    singular="Room",
    plural="Rooms",
    scope=scope,
    guard=guard,
    children=[(Bed.room_id, "beds"), (RoomAmenity.room_id, "amenities")],
    order_by=[Room.room_number],
)
