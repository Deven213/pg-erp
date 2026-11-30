import uuid

from sqlalchemy import ForeignKey, Index, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.elements import conv

from app.common.models import Base, IdMixin, SoftDeleteMixin


class RolePermission(IdMixin, SoftDeleteMixin, Base):
    """(The existing table has no timestamp columns.)"""

    __tablename__ = "role_permissions"
    __table_args__ = (
        Index(
            conv("role_permissions_active_unique"),
            "role_id",
            "permission_id",
            unique=True,
            postgresql_where=text("is_deleted = false"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    role_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("roles.id", name=conv("role_permissions_role_id_fkey")), nullable=False
    )
    permission_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("permissions.id", name=conv("role_permissions_permission_id_fkey")), nullable=False
    )
