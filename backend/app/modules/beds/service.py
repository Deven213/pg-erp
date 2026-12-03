"""Beds belong to a room; isolation follows bed → room → … → business.

Capacity (D2): a room never holds more beds than its sharing capacity. Checked when a bed is created or moved
to another room; the room row is locked first so two simultaneous requests can't both take the last slot.
Occupied beds can't be deleted or moved. Until resident allocations exist (Phase C2), bed status is set by the
Owner/Manager; "occupied" then stands in for an active resident.
"""

from sqlalchemy import func, select

from app.common.crud import CrudService, ResourceSpec
from app.common.scoping import require_parent, restrict
from app.core.exceptions import Conflict
from app.modules.beds.models import Bed
from app.modules.beds.schemas import BedOut, BedUpsert
from app.modules.floors.models import Floor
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
    room_id = data.get("room_id") or (existing.room_id if existing is not None else None)
    if existing is not None and room_id == existing.room_id:
        return  # same room: no capacity change
    if existing is not None and existing.status == "occupied":
        raise Conflict("Free this bed before moving it to another room.", message="Bed is occupied.")
    room = db.scalars(select(Room).where(Room.id == room_id).with_for_update()).one()
    used = db.scalar(select(func.count()).select_from(Bed).where(Bed.room_id == room_id, Bed.is_deleted.is_(False)))
    if used >= room.capacity:
        raise Conflict(
            f"Room {room.room_number} is full: it has {used} of {room.capacity} beds. "
            "Increase its sharing capacity to add another bed.",
            message="Room is full.",
        )


def delete_guard(db, principal, bed):
    if bed.status == "occupied":
        raise Conflict("Free this bed before deleting it.", message="Bed is occupied.")


SPEC: ResourceSpec[Bed] = ResourceSpec(
    model=Bed,
    upsert_schema=BedUpsert,
    out_schema=BedOut,
    singular="Bed",
    plural="Beds",
    scope=scope,
    guard=guard,
    delete_guard=delete_guard,
    order_by=[Bed.bed_number],
    filters={
        "room_id": (Bed.room_id, "room"),
        "floor_id": (Room.floor_id, "floor"),
        "building_id": (Floor.building_id, "building"),
        "property_id": (Property.id, "property"),
    },
)
