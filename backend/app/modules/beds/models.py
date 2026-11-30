import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, IdMixin, TimestampMixin

BED_STATUSES = ("available", "occupied", "reserved", "maintenance", "inactive")


class Bed(IdMixin, TimestampMixin, Base):
    __tablename__ = "beds"
    __table_args__ = (
        UniqueConstraint("room_id", "bed_number", name="uq_beds_room_number"),
        CheckConstraint("status IN ('available','occupied','reserved','maintenance','inactive')", name="status_valid"),
        CheckConstraint("monthly_rent >= 0", name="monthly_rent_non_negative"),
    )

    room_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("rooms.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    bed_number: Mapped[str] = mapped_column(String(30), nullable=False)
    bed_type: Mapped[str] = mapped_column(String(50), nullable=False)
    monthly_rent: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="available", index=True)
