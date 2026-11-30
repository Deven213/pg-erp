from sqlalchemy import String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.elements import conv

from app.common.models import Base, CreatedAtMixin, IdMixin, SoftDeleteMixin


class Permission(IdMixin, SoftDeleteMixin, CreatedAtMixin, Base):
    """Platform-wide permission keys grouped by module. (No updated_at column.)"""

    __tablename__ = "permissions"
    __table_args__ = (UniqueConstraint("permission_key", name=conv("permissions_permission_key_key")),)

    permission_key: Mapped[str] = mapped_column(String(100), nullable=False)
    module: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
