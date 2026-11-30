import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Text, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.elements import conv

from app.common.models import Base, CreatedAtMixin, IdMixin, SoftDeleteMixin


class Building(IdMixin, SoftDeleteMixin, CreatedAtMixin, Base):
    """(No updated_at column in the existing table.)"""

    __tablename__ = "buildings"
    __table_args__ = (
        CheckConstraint("total_floors >= 0", name=conv("buildings_total_floors_check")),
        Index(
            conv("buildings_active_code_unique"),
            "property_id",
            "building_code",
            unique=True,
            postgresql_where=text("is_deleted = false"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    property_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("properties.id", name=conv("buildings_property_id_fkey")), nullable=False
    )
    building_name: Mapped[str] = mapped_column(String(100), nullable=False)
    building_code: Mapped[str] = mapped_column(String(50), nullable=False)
    total_floors: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active", server_default="active")
