from pydantic import Field

from app.common.schemas import RecordSchema, UpsertSchema


class TenantUpsert(UpsertSchema):
    business_name: str = Field(min_length=1, max_length=200)
    owner_name: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=1, max_length=255)
    phone: str | None = Field(default=None, max_length=20)
    address: str | None = None
    city: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    status: str = Field(default="active", min_length=1, max_length=20)


class TenantOut(RecordSchema):
    business_name: str
    owner_name: str
    email: str
    phone: str | None
    address: str | None
    city: str | None
    state: str | None
    status: str
