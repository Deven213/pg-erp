"""Rooms belong to a floor; isolation follows room → floor → building → property → business.

Sharing capacity (D2): `capacity` is the number of beds the room is configured for (2-sharing → 2). It can't be
lowered below the room's current number of beds, and can't change at all while any bed in the room is occupied.
Until resident allocations exist (Phase C2), an "occupied" bed status stands in for an active resident.
These rules live here (new backend), not in the database, so the old backend's writes are unaffected.
"""

from sqlalchemy import select

from app.common.crud import CrudService, ResourceSpec
from app.common.scoping import require_parent, restrict
from app.core.exceptions import Conflict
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


def active_beds(db, room_id) -> list[Bed]:
    return list(db.scalars(select(Bed).where(Bed.room_id == room_id, Bed.is_deleted.is_(False))).all())


def guard(db, principal, data, existing):
    require_parent(CrudService(floors.SPEC, db, principal), data.get("floor_id"), "floor")
    new_capacity = data.get("capacity")
    if existing is None or new_capacity is None or new_capacity == existing.capacity:
        return
    beds = active_beds(db, existing.id)
    if any(b.status == "occupied" for b in beds):
        raise Conflict("Sharing capacity can't change while the room has occupied beds.", message="Room is in use.")
    if len(beds) > new_capacity:
        raise Conflict(
            f"This room has {len(beds)} beds. Remove beds before lowering its sharing capacity to {new_capacity}.",
            message="Capacity is too low.",
        )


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
    filters={
        "floor_id": (Room.floor_id, "floor"),
        "building_id": (Floor.building_id, "building"),
        "property_id": (Property.id, "property"),
    },
)
