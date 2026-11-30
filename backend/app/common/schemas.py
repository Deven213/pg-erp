"""Shared schema base classes."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class UpsertSchema(BaseModel):
    """Request body for POST create/update. `id` absent → create; `id` present → update that record.
    Unknown fields are ignored, as in the existing API."""

    model_config = ConfigDict(extra="ignore")

    id: uuid.UUID | None = None


class RecordSchema(BaseModel):
    """Response record: every upsert field plus id and the timestamps the table actually has
    (some existing tables have no updated_at, and role_permissions has no timestamps; those are null)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime | None = None
    updated_at: datetime | None = None
