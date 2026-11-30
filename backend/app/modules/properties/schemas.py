import uuid

from pydantic import Field

from app.common.schemas import RecordSchema, UpsertSchema


class PropertyUpsert(UpsertSchema):
    tenant_id: uuid.UUID
    property_name: str = Field(min_length=1, max_length=200)
    property_code: str = Field(min_length=1, max_length=50)
    address: str
    city: str = Field(min_length=1, max_length=100)
    state: str = Field(min_length=1, max_length=100)
    pincode: str = Field(min_length=1, max_length=10)
    property_type: str = Field(min_length=1, max_length=50)
    description: str | None = None
    image_url: str | None = None
    status: str = Field(default="active", min_length=1, max_length=20)


class PropertyOut(RecordSchema):
    tenant_id: uuid.UUID
    property_name: str
    property_code: str
    address: str
    city: str
    state: str
    pincode: str
    property_type: str
    description: str | None
    image_url: str | None
    status: str
