import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql.elements import conv

from app.common.models import Base, CreatedAtMixin, IdMixin, SoftDeleteMixin


class AuthSession(IdMixin, SoftDeleteMixin, CreatedAtMixin, Base):
    """One row per issued refresh token (existing table: auth_sessions).
    Only the SHA-256 hash is stored; rotation sets revoked_at on the old row."""

    __tablename__ = "auth_sessions"
    __table_args__ = (UniqueConstraint("refresh_token_hash", name=conv("auth_sessions_refresh_token_hash_key")),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", name=conv("auth_sessions_user_id_fkey")), nullable=False
    )
    refresh_token_hash: Mapped[str] = mapped_column(Text, nullable=False)
    device_info: Mapped[str | None] = mapped_column(Text)
    ip_address: Mapped[str | None] = mapped_column(String(45).with_variant(INET(), "postgresql"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
