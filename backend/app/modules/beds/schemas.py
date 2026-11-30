import uuid
from decimal import Decimal
from typing import Literal

from pydantic import Field

from app.common.schemas import RecordSchema, UpsertSchema

BedStatus = Literal["available", "occupied", "reserved", "maintenance", "inactive"]


class BedUpsert(UpsertSchema):
    room_id: uuid.UUID
    bed_number: str = Field(min_length=1, max_length=30)
    bed_type: str = Field(min_length=1, max_length=50)
    monthly_rent: Decimal = Field(ge=0, max_digits=12, decimal_places=2)
    status: BedStatus = "available"


class BedOut(RecordSchema):
    room_id: uuid.UUID
    bed_number: str
    bed_type: str
    monthly_rent: Decimal
    status: str
