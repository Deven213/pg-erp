import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.elements import conv

from app.common.models import Base, CreatedAtMixin, IdMixin, SoftDeleteMixin


class Floor(IdMixin, SoftDeleteMixin, CreatedAtMixin, Base):
    """(No updated_at column in the existing table.)"""

    __tablename__ = "floors"
    __table_args__ = (
        CheckConstraint("total_rooms >= 0", name=conv("floors_total_rooms_check")),
        Index(
            conv("floors_active_number_unique"),
            "building_id",
            "floor_number",
            unique=True,
            postgresql_where=text("is_deleted = false"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    building_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("buildings.id", name=conv("floors_building_id_fkey")), nullable=False
    )
    floor_number: Mapped[int] = mapped_column(Integer, nullable=False)
    floor_name: Mapped[str] = mapped_column(String(50), nullable=False)
    total_rooms: Mapped[int] = mapped_column(Integer, nullable=False)
