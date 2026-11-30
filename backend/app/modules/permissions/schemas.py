from pydantic import Field

from app.common.schemas import RecordSchema, UpsertSchema


class PermissionUpsert(UpsertSchema):
    permission_key: str = Field(min_length=1, max_length=100)
    module: str = Field(min_length=1, max_length=100)
    description: str | None = None


class PermissionOut(RecordSchema):
    permission_key: str
    module: str
    description: str | None
