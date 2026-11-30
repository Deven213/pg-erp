import uuid

from pydantic import Field

from app.common.schemas import RecordSchema, UpsertSchema


class UserUpsert(UpsertSchema):
    tenant_id: uuid.UUID
    full_name: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=1, max_length=255)
    mobile_number: str = Field(min_length=1, max_length=20)
    #: Plain text, only on create or when changing it. Stored as a hash; never returned.
    password: str | None = Field(default=None, min_length=8, max_length=128)
    profile_image: str | None = None
    is_active: bool = True
    is_verified: bool = False


class UserOut(RecordSchema):
    """No password or hash, ever."""

    tenant_id: uuid.UUID
    full_name: str
    email: str
    mobile_number: str
    profile_image: str | None
    is_active: bool
    is_verified: bool
