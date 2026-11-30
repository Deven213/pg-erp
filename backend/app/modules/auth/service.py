"""Login, token refresh (with rotation) and logout."""

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.exceptions import LoginFailed, LogoutFailed, RefreshFailed
from app.core.permissions import normalise_role
from app.core.security import create_access_token, hash_refresh_token, new_refresh_token, verify_password
from app.modules.auth.repository import AuthSessionRepository
from app.modules.auth.schemas import SessionUser, TokenData
from app.modules.tenants.models import Tenant
from app.modules.users.models import User
from app.modules.users.repository import UserRepository


class AuthService:
    def __init__(self, db: Session, device_info: str | None = None):
        self.db = db
        self.device_info = (device_info or "")[:500] or None
        self.users = UserRepository(db)
        self.sessions = AuthSessionRepository(db)

    def _can_sign_in(self, user: User | None) -> bool:
        if user is None or not user.is_active or user.is_deleted:
            return False
        tenant = self.db.get(Tenant, user.tenant_id)
        return tenant is not None and not tenant.is_deleted and tenant.status == "active"

    def _issue(self, user: User) -> TokenData:
        roles = [normalise_role(r) for r in self.users.role_names(user.id)]
        access, expires_in = create_access_token(user_id=user.id, tenant_id=user.tenant_id, roles=roles)
        refresh, refresh_hash, refresh_expires = new_refresh_token()
        self.sessions.add(user.id, refresh_hash, refresh_expires, self.device_info)
        self.db.commit()
        return TokenData(
            access_token=access,
            refresh_token=refresh,
            expires_in=expires_in,
            user=SessionUser(
                id=user.id, full_name=user.full_name, email=user.email, tenant_id=user.tenant_id, roles=roles
            ),
        )

    def login(self, email: str, password: str) -> TokenData:
        user = self.users.get_by_email(email)
        # Same error for unknown email, wrong password, inactive user or suspended business.
        password_ok = verify_password(password, user.password_hash if user else None)
        if not password_ok or not self._can_sign_in(user):
            raise LoginFailed()
        assert user is not None
        user.last_login_at = datetime.now(UTC)
        return self._issue(user)

    def refresh(self, refresh_token: str) -> TokenData:
        row = self.sessions.find(hash_refresh_token(refresh_token))
        if row is None:
            raise RefreshFailed()
        if row.revoked_at is not None:
            # A revoked token being reused suggests it was stolen: end every session for this user.
            self.sessions.revoke_all_for_user(row.user_id)
            self.db.commit()
            raise RefreshFailed()
        user = self.users.get_active(row.user_id)
        if not self.sessions.is_usable(row) or not self._can_sign_in(user):
            raise RefreshFailed()
        self.sessions.revoke(row)  # rotation: each refresh token works once
        assert user is not None
        return self._issue(user)

    def logout(self, refresh_token: str) -> None:
        row = self.sessions.find(hash_refresh_token(refresh_token))
        if row is None or not self.sessions.is_usable(row):
            raise LogoutFailed()
        self.sessions.revoke(row)
        self.db.commit()
