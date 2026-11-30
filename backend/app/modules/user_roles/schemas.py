import uuid

from app.common.schemas import RecordSchema, UpsertSchema


class UserRoleUpsert(UpsertSchema):
    user_id: uuid.UUID
    role_id: uuid.UUID
    tenant_id: uuid.UUID


class UserRoleOut(RecordSchema):
    user_id: uuid.UUID
    role_id: uuid.UUID
    tenant_id: uuid.UUID
