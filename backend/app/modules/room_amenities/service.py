from app.common.crud import CrudService, ResourceSpec
from app.common.scoping import require_parent, restrict
from app.modules.properties.models import Property
from app.modules.room_amenities.models import RoomAmenity
from app.modules.room_amenities.schemas import RoomAmenityOut, RoomAmenityUpsert
from app.modules.rooms import service as rooms
from app.modules.rooms.models import Room


def scope(stmt, principal):
    return restrict(
        rooms.join_to_property(stmt.join(Room, RoomAmenity.room_id == Room.id).where(Room.is_deleted.is_(False))),
        principal,
        Property.tenant_id,
    )


def guard(db, principal, data, existing):
    require_parent(CrudService(rooms.SPEC, db, principal), data.get("room_id"), "room")


SPEC: ResourceSpec[RoomAmenity] = ResourceSpec(
    model=RoomAmenity,
    upsert_schema=RoomAmenityUpsert,
    out_schema=RoomAmenityOut,
    singular="Room amenity",
    plural="Room amenities",
    scope=scope,
    guard=guard,
    order_by=[RoomAmenity.amenity_name],
)
