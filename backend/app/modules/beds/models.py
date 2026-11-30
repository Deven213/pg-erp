import uuid
from decimal import Decimal

from sqlalchemy import CheckConstraint, ForeignKey, Index, Numeric, String, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.elements import conv

from app.common.models import Base, CreatedAtMixin, IdMixin, SoftDeleteMixin, UpdatedAtMixin

BED_STATUSES = ("available", "occupied", "reserved", "maintenance", "inactive")


class Bed(IdMixin, SoftDeleteMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    __tablename__ = "beds"
    __table_args__ = (
        CheckConstraint("monthly_rent >= 0", name=conv("beds_monthly_rent_check")),
        CheckConstraint(
            "status IN ('available','occupied','reserved','maintenance','inactive')", name=conv("beds_status_check")
        ),
        Index(
            conv("beds_active_number_unique"),
            "room_id",
            "bed_number",
            unique=True,
            postgresql_where=text("is_deleted = false"),
            sqlite_where=text("is_deleted = 0"),
        ),
    )

    room_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("rooms.id", name=conv("beds_room_id_fkey")), nullable=False
    )
    bed_number: Mapped[str] = mapped_column(String(30), nullable=False)
    bed_type: Mapped[str] = mapped_column(String(50), nullable=False)
    monthly_rent: Mapped[Decimal] = mapped_column(Numeric, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="available", server_default="available")
