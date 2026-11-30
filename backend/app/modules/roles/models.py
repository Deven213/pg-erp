from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, IdMixin, TimestampMixin


class Role(IdMixin, TimestampMixin, Base):
    """Platform-wide role definitions (e.g. owner, admin, resident, super_admin)."""

    __tablename__ = "roles"

    name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
