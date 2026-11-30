import uuid

from sqlalchemy import ForeignKey, String, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, IdMixin, TimestampMixin


class RoomAmenity(IdMixin, TimestampMixin, Base):
    __tablename__ = "room_amenities"
    __table_args__ = (UniqueConstraint("room_id", "amenity_name", name="uq_room_amenities_room_name"),)

    room_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False, index=True
    )
    amenity_name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
