import uuid

from sqlalchemy import ForeignKey, Index, String, Text, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.elements import conv

from app.common.models import Base, CreatedAtMixin, IdMixin, SoftDeleteMixin


class RoomAmenity(IdMixin, SoftDeleteMixin, CreatedAtMixin, Base):
    """(No updated_at column in the existing table.)"""

    __tablename__ = "room_amenities"
    __table_args__ = (
        Index(
            conv("room_amenities_active_name_unique"),
            "room_id",
            "amenity_name",
            unique=True,
            postgresql_where=text("is_deleted = false"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    room_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("rooms.id", name=conv("room_amenities_room_id_fkey")), nullable=False
    )
    amenity_name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
