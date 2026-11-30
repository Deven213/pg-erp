import uuid
from decimal import Decimal

from pydantic import Field

from app.common.schemas import RecordSchema, UpsertSchema


class RoomUpsert(UpsertSchema):
    floor_id: uuid.UUID
    room_number: str = Field(min_length=1, max_length=30)
    room_type: str = Field(min_length=1, max_length=50)
    capacity: int = Field(gt=0)
    #: The existing API accepts a number or a numeric string.
    monthly_rent: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    description: str | None = None
    status: str = Field(default="active", min_length=1, max_length=20)


class RoomOut(RecordSchema):
    floor_id: uuid.UUID
    room_number: str
    room_type: str
    capacity: int
    monthly_rent: Decimal
    description: str | None
    status: str
