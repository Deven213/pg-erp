import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.modules.auth.models import RefreshToken


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


class RefreshTokenRepository:
    def __init__(self, db: Session):
        self.db = db

    def add(self, user_id: uuid.UUID, token_hash: str, expires_at: datetime) -> RefreshToken:
        row = RefreshToken(user_id=user_id, token_hash=token_hash, expires_at=expires_at)
        self.db.add(row)
        return row

    def find(self, token_hash: str) -> RefreshToken | None:
        return self.db.scalars(select(RefreshToken).where(RefreshToken.token_hash == token_hash)).first()

    @staticmethod
    def is_usable(row: RefreshToken) -> bool:
        return row.revoked_at is None and _aware(row.expires_at) > datetime.now(UTC)

    def revoke(self, row: RefreshToken) -> None:
        row.revoked_at = datetime.now(UTC)

    def revoke_all_for_user(self, user_id: uuid.UUID) -> None:
        self.db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=datetime.now(UTC))
        )
