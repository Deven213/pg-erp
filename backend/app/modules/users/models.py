import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Text, UniqueConstraint, Uuid, true
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.elements import conv

from app.common.models import Base, CreatedAtMixin, IdMixin, SoftDeleteMixin, UpdatedAtMixin


class User(IdMixin, SoftDeleteMixin, CreatedAtMixin, UpdatedAtMixin, Base):
    """A login (owner, staff, resident or platform admin). Email and mobile number are unique platform-wide."""

    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name=conv("users_email_key")),
        UniqueConstraint("mobile_number", name=conv("users_mobile_number_key")),
        # Lets user_roles reference (user_id, tenant_id) so a role can't point at another business's user.
        Index(conv("users_id_tenant_id_unique"), "id", "tenant_id", unique=True),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("tenants.id", name=conv("users_tenant_id_fkey")), nullable=False
    )
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    mobile_number: Mapped[str] = mapped_column(String(20), nullable=False)
    #: Argon2id hash (bcrypt also accepted). Never returned by the API.
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    profile_image: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=true())
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
