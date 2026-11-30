import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.roles.models import Role
from app.modules.user_roles.models import UserRole
from app.modules.users.models import User


class UserRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_email(self, email: str) -> User | None:
        """Login lookup: only users that have not been deleted."""
        stmt = select(User).where(func.lower(User.email) == email.strip().lower(), User.is_deleted.is_(False))
        return self.db.scalars(stmt).first()

    def get_active(self, user_id: uuid.UUID) -> User | None:
        stmt = select(User).where(User.id == user_id, User.is_active.is_(True), User.is_deleted.is_(False))
        return self.db.scalars(stmt).first()

    def role_names(self, user_id: uuid.UUID) -> list[str]:
        stmt = (
            select(Role.name)
            .join(UserRole, UserRole.role_id == Role.id)
            .join(User, User.id == UserRole.user_id)
            .where(
                UserRole.user_id == user_id,
                UserRole.tenant_id == User.tenant_id,
                UserRole.is_deleted.is_(False),
                Role.is_deleted.is_(False),
            )
            .order_by(Role.name)
        )
        return list(self.db.scalars(stmt).all())

    def value_taken(self, column, value: str, exclude_id: uuid.UUID | None = None) -> bool:
        """Email and mobile number are unique across ALL rows (the database constraint includes deleted users)."""
        stmt = select(User.id).where(func.lower(column) == value.strip().lower())
        if exclude_id is not None:
            stmt = stmt.where(User.id != exclude_id)
        return self.db.scalars(stmt).first() is not None
