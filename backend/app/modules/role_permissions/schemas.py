import uuid

from app.common.schemas import RecordSchema, UpsertSchema


class RolePermissionUpsert(UpsertSchema):
    role_id: uuid.UUID
    permission_id: uuid.UUID


class RolePermissionOut(RecordSchema):
    role_id: uuid.UUID
    permission_id: uuid.UUID
