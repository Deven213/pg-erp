import uuid

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    email: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=20, max_length=256)


class SessionUser(BaseModel):
    id: uuid.UUID
    full_name: str
    email: str
    tenant_id: uuid.UUID | None
    #: Lower-case role names, e.g. ["owner"]. The mobile app maps owner/resident to its two experiences.
    roles: list[str]


class TokenData(BaseModel):
    """`data` of login and refresh. Field names match what the mobile app reads (src/auth/authContract.ts)."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"  # noqa: S105 - OAuth token type, not a secret
    expires_in: int
    user: SessionUser
