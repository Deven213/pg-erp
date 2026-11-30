from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, CreatedAtMixin, IdMixin, SoftDeleteMixin, UpdatedAtMixin


class Tenant(IdMixin, SoftDeleteMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """A PG business (table: tenants). Every business record belongs to exactly one tenant."""

    __tablename__ = "tenants"

    business_name: Mapped[str] = mapped_column(String(200), nullable=False)
    owner_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(20))
    address: Mapped[str | None] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(String(100))
    state: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active", server_default="active")
