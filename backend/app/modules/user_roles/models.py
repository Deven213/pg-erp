import uuid

from sqlalchemy import ForeignKey, ForeignKeyConstraint, Index, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.elements import conv

from app.common.models import Base, CreatedAtMixin, IdMixin, SoftDeleteMixin


class UserRole(IdMixin, SoftDeleteMixin, CreatedAtMixin, Base):
    """Assigns a role to a user within a business. The (user_id, tenant_id) foreign key makes the database itself
    refuse a role that points at another business's user. (No updated_at column.)"""

    __tablename__ = "user_roles"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id", "tenant_id"], ["users.id", "users.tenant_id"], name=conv("user_roles_user_id_tenant_id_fkey")
        ),
        Index(
            conv("user_roles_active_unique"),
            "user_id",
            "role_id",
            "tenant_id",
            unique=True,
            postgresql_where=text("is_deleted = false"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    role_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("roles.id", name=conv("user_roles_role_id_fkey")), nullable=False
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("tenants.id", name=conv("user_roles_tenant_id_fkey")), nullable=False
    )
