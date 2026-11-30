import uuid

from pydantic import Field

from app.common.schemas import RecordSchema, UpsertSchema


class BuildingUpsert(UpsertSchema):
    property_id: uuid.UUID
    building_name: str = Field(min_length=1, max_length=100)
    building_code: str = Field(min_length=1, max_length=50)
    total_floors: int = Field(ge=0)
    description: str | None = None
    status: str = Field(default="active", min_length=1, max_length=20)


class BuildingOut(RecordSchema):
    property_id: uuid.UUID
    building_name: str
    building_code: str
    total_floors: int
    description: str | None
    status: str
