import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.modules.auth.models import AuthSession


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


class AuthSessionRepository:
    """Refresh-token sessions in the existing `auth_sessions` table."""

    def __init__(self, db: Session):
        self.db = db

    def add(self, user_id: uuid.UUID, token_hash: str, expires_at: datetime, device_info: str | None) -> AuthSession:
        row = AuthSession(
            user_id=user_id, refresh_token_hash=token_hash, expires_at=expires_at, device_info=device_info
        )
        self.db.add(row)
        return row

    def find(self, token_hash: str) -> AuthSession | None:
        stmt = select(AuthSession).where(AuthSession.refresh_token_hash == token_hash)
        return self.db.scalars(stmt).first()

    @staticmethod
    def is_usable(row: AuthSession) -> bool:
        return not row.is_deleted and row.revoked_at is None and _aware(row.expires_at) > datetime.now(UTC)

    def revoke(self, row: AuthSession) -> None:
        row.revoked_at = datetime.now(UTC)

    def revoke_all_for_user(self, user_id: uuid.UUID) -> None:
        self.db.execute(
            update(AuthSession)
            .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )
