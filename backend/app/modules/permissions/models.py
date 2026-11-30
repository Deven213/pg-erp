from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, IdMixin, TimestampMixin


class Permission(IdMixin, TimestampMixin, Base):
    """Platform-wide permission keys, grouped by module (e.g. properties.manage)."""

    __tablename__ = "permissions"

    permission_key: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    module: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text)
