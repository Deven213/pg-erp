from sqlalchemy import String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.elements import conv

from app.common.models import Base, CreatedAtMixin, IdMixin, SoftDeleteMixin


class Role(IdMixin, SoftDeleteMixin, CreatedAtMixin, Base):
    """Platform-wide roles. Existing: owner, manager, accountant, caretaker, super_admin. (No updated_at column.)"""

    __tablename__ = "roles"
    __table_args__ = (UniqueConstraint("name", name=conv("roles_name_key")),)

    name: Mapped[str] = mapped_column(String(50), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
