from pydantic import Field

from app.common.schemas import RecordSchema, UpsertSchema


class RoleUpsert(UpsertSchema):
    name: str = Field(min_length=1, max_length=50)
    description: str | None = None


class RoleOut(RecordSchema):
    name: str
    description: str | None
