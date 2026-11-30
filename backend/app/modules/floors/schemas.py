import uuid

from pydantic import Field

from app.common.schemas import RecordSchema, UpsertSchema


class FloorUpsert(UpsertSchema):
    building_id: uuid.UUID
    floor_number: int
    floor_name: str = Field(min_length=1, max_length=50)
    total_rooms: int = Field(ge=0)


class FloorOut(RecordSchema):
    building_id: uuid.UUID
    floor_number: int
    floor_name: str
    total_rooms: int
